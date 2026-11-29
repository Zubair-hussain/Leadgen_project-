"""Authenticated, owner-scoped prospect import, research and draft endpoints."""
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from leadgen import gemini
from outreach.models import OutreachMessage, Suppression
from outreach.serializers import OutreachMessageSerializer
from .models import Prospect
from . import prospecting, company_research
from .services import EmailVerifier


class ProspectThrottle(UserRateThrottle):
    scope = 'prospecting'
    rate = '30/min'


class ProspectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prospect
        fields = ['id', 'linkedin_url', 'uploaded', 'enrichment', 'traffic',
                  'enrichment_status', 'note', 'checked_at', 'message_id']


class ProspectView(APIView):
    throttle_classes = [ProspectThrottle]

    def get(self, request):
        return Response({'results': ProspectSerializer(Prospect.objects.filter(owner=request.user)[:500], many=True).data,
                         'providers': {'apollo': bool(getattr(settings, 'APOLLO_API_KEY', '')),
                                       'website_research': True,
                                       'ai': gemini.is_configured()}})

    def post(self, request):
        """Preview never saves. Confirm accepts only validated rows, never client provider data."""
        if request.FILES.get('file'):
            return Response(prospecting.preview_file(request.FILES['file']))
        rows = request.data.get('rows')
        if not isinstance(rows, list) or not rows or len(rows) > prospecting.MAX_ROWS:
            raise ValidationError('Provide between 1 and 500 preview rows.')
        rows = [prospecting.clean_row(row) for row in rows]
        created = 0
        with transaction.atomic():
            for row in rows:
                _, added = Prospect.objects.get_or_create(owner=request.user, linkedin_url=row['linkedin_url'],
                                                          defaults={'uploaded': row})
                created += int(added)
        return Response({'created': created, 'duplicates': len(rows) - created}, status=201)


class DraftInput(serializers.Serializer):
    offer = serializers.CharField(max_length=3000)
    sender = serializers.CharField(max_length=200)


class SaveDraftInput(serializers.Serializer):
    subject = serializers.CharField(max_length=200)
    body = serializers.CharField(max_length=10000)
    to_email = serializers.EmailField(required=False)


class ResearchInput(serializers.Serializer):
    website = serializers.CharField(max_length=500)


class CompanyResearchView(APIView):
    throttle_classes = [ProspectThrottle]

    def post(self, request):
        data = ResearchInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            if request.data.get('query'):
                query = serializers.CharField(max_length=200).run_validation(request.data['query'])
                return Response({'competitor_search': company_research.competitors(data.validated_data['website'], query)})
            return Response(company_research.analyze(data.validated_data['website']))
        except company_research.ResearchError as exc:
            return Response({'error': str(exc)}, status=422)


class ProspectActionView(APIView):
    throttle_classes = [ProspectThrottle]

    def post(self, request, pk, action):
        prospect = get_object_or_404(Prospect, pk=pk, owner=request.user)
        try:
            if action == 'enrich':
                prospect.enrichment = prospecting.enrich(prospect.linkedin_url)
                prospect.enrichment_status = 'matched' if prospect.enrichment else 'no_match'
                prospect.checked_at = timezone.now()
                prospect.note = '' if prospect.enrichment else 'Apollo found no matching person.'
                prospect.save(update_fields=['enrichment', 'enrichment_status', 'checked_at', 'note'])
            elif action == 'research':
                website = request.data.get('website') or prospect.enrichment.get('website') or prospect.uploaded.get('website', '')
                data = ResearchInput(data={'website': website})
                data.is_valid(raise_exception=True)
                prospect.traffic = company_research.analyze(data.validated_data['website'])
                prospect.uploaded['website'] = prospect.traffic['website']
                prospect.save(update_fields=['traffic', 'uploaded'])
            elif action == 'competitors':
                query = serializers.CharField(max_length=200).run_validation(request.data.get('query', ''))
                website = prospect.traffic.get('website') or prospect.uploaded.get('website', '')
                prospect.traffic['competitor_search'] = company_research.competitors(website, query)
                prospect.save(update_fields=['traffic'])
            elif action == 'draft':
                data = DraftInput(data=request.data)
                data.is_valid(raise_exception=True)
                return Response(prospecting.draft_text(prospect, **data.validated_data))
            elif action == 'save-draft':
                data = SaveDraftInput(data=request.data)
                data.is_valid(raise_exception=True)
                payload = dict(data.validated_data)
                email = payload.pop('to_email', None) or prospect.enrichment.get('email') or prospect.uploaded.get('email', '')
                allowed = [prospect.enrichment.get('email', ''), prospect.uploaded.get('email', '')]
                allowed += [item.get('email', '') for item in prospect.traffic.get('public_emails', [])]
                if email.lower() not in [value.lower() for value in allowed]:
                    raise ValidationError('Choose an imported, enriched or publicly discovered company email.')
                if not EmailVerifier.is_valid_syntax(email):
                    raise ValidationError('No valid business email available. Enrich the profile or supply an email on import.')
                email = EmailVerifier.normalize_email(email)
                if Suppression.objects.filter(owner=request.user, email=email).exists():
                    raise ValidationError('Recipient is on your do-not-contact list.')
                # Domain validation does not claim the individual mailbox exists.
                if not EmailVerifier.verify_domain(email):
                    raise ValidationError('Email domain has no MX records.')
                with transaction.atomic():
                    prospect = Prospect.objects.select_for_update().get(pk=prospect.pk)
                    if prospect.message_id:
                        return Response({'error': 'A draft already exists for this profile.'}, status=409)
                    # bulk_create avoids notifying before the manual-review relationship exists.
                    message = OutreachMessage(owner=request.user, to_email=email, **payload)
                    OutreachMessage.objects.bulk_create([message])
                    prospect.message = message
                    prospect.save(update_fields=['message'])
                return Response(OutreachMessageSerializer(message, context={'request': request}).data, status=201)
            else:
                return Response({'error': 'Unknown action.'}, status=404)
        except prospecting.ProviderError as exc:
            return Response({'error': str(exc)}, status=502)
        except company_research.ResearchError as exc:
            return Response({'error': str(exc)}, status=422)
        except gemini.GeminiError:
            return Response({'error': 'AI drafting unavailable. Check the backend Gemini configuration or retry.'}, status=503)
        return Response(ProspectSerializer(prospect).data)
