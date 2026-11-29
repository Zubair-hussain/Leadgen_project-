'use client';

import React, { useEffect, useState } from 'react';
import api from '../../services/api';

const errorText = error => {
  const data = error.response?.data;
  return typeof data === 'string' ? data : data?.error || data?.detail || (data ? JSON.stringify(data) : 'Request failed. Please retry.');
};

function ResearchReport({ report }) {
  const check = value => value ? 'Present' : 'Not observed';
  return <div>
    <strong>{report.title || report.domain || 'Company report'}</strong>
    <p>{report.description}</p>
    <p className="csub">Researched {report.retrieved_at ? new Date(report.retrieved_at).toLocaleString() : ''} · Public website sources</p>
    <p>Industry signals: {report.industry_signals?.join(', ') || 'Unknown'}</p>
    <p>Technology signals: {report.technologies?.join(', ') || 'None identified'}</p>
    <p className="csub">Signals are inferred from the visible page; review them before using.</p>
    {!!report.service_signals?.length && <><strong>Services and page headings</strong><ul>{report.service_signals.map((text, index) => <li key={index}>{text}</li>)}</ul></>}
    {!!report.seo && <p>SEO: {report.seo.h1_count} main headings · {report.seo.images_missing_alt} images missing alternative text · Canonical URL: {check(report.seo.canonical)}</p>}
    {!!report.security && <p>HTTPS: {check(report.security.https)} · HSTS: {check(report.security.hsts)} · Content security policy: {check(report.security.content_security_policy)}</p>}
    <p className="csub">Header and HTML observations are basic checks, not a security audit.</p>
    <strong>Published business emails</strong>
    {report.public_emails?.length ? <ul>{report.public_emails.map((item, index) => <li key={index}>{item.email} — <a href={item.source_url} target="_blank" rel="noopener noreferrer">Source</a></li>)}</ul> : <p className="csub">No public email found on the pages checked.</p>}
    <p className="csub">These addresses are publicly listed, not verified personal mailboxes.</p>
    {!!report.social_links?.length && <><strong>Company social profiles</strong><ul>{report.social_links.map(url => <li key={url}><a href={url} target="_blank" rel="noopener noreferrer">{url}</a></li>)}</ul></>}
    <p>Visitor counts, audience demographics and traffic sources: unavailable from public pages.</p>
    {!!report.competitor_search && <><strong>Potential competitors</strong><p className="csub">{report.competitor_search.note}</p><ul>{report.competitor_search.results.map((item, index) => <li key={index}><a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}</a><p className="csub">{item.snippet}</p></li>)}</ul></>}
    {!!report.sources?.length && <><strong>Sources checked</strong><ul>{report.sources.map(source => <li key={source.url}><a href={source.url} target="_blank" rel="noopener noreferrer">{source.title || source.url}</a></li>)}</ul></>}
    {report.warnings?.map((warning, index) => <p key={index} className="csub">{warning}</p>)}
  </div>;
}

export default function ProspectImport({ onSaved }) {
  const [contacts, setContacts] = useState([]);
  const [providers, setProviders] = useState({});
  const [preview, setPreview] = useState(null);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [offer, setOffer] = useState('');
  const [sender, setSender] = useState('');
  const [editor, setEditor] = useState(null);
  const [insights, setInsights] = useState(null);
  const [website, setWebsite] = useState('');
  const [contactWebsites, setContactWebsites] = useState({});
  const [competitorQuery, setCompetitorQuery] = useState('');

  const load = async () => {
    const { data } = await api.get('prospects/');
    setContacts(data.results || []);
    setProviders(data.providers || {});
  };
  useEffect(() => { load().catch(error => setNotice(errorText(error))); }, []);

  const run = async action => {
    setBusy(true);
    setNotice('');
    try { await action(); } catch (error) { setNotice(errorText(error)); }
    finally { setBusy(false); }
  };
  const upload = event => {
    const file = event.target.files?.[0];
    if (!file) return;
    setPreview(null);
    run(async () => {
      const form = new FormData();
      form.append('file', file);
      const { data } = await api.post('prospects/', form, { headers: { 'Content-Type': 'multipart/form-data' } });
      setPreview(data);
    });
    event.target.value = '';
  };
  const confirm = () => run(async () => {
    const { data } = await api.post('prospects/', { rows: preview.rows });
    setNotice(`Imported ${data.created} contacts; ${data.duplicates} duplicates skipped.`);
    setPreview(null);
    await load();
  });
  const act = (contact, action) => run(async () => {
    const payload = action === 'draft' ? { offer, sender } : action === 'research' ? { website: contactWebsites[contact.id] || contact.enrichment.website || contact.uploaded.website } : {};
    const { data } = await api.post(`prospects/${contact.id}/${action}/`, payload);
    if (action === 'draft') setEditor({ ...data, contact, to_email: contact.enrichment.email || contact.uploaded.email || contact.traffic?.public_emails?.[0]?.email || '' });
    else {
      if (action === 'research') setInsights({ report: data.traffic, contactId: contact.id });
      await load();
    }
  });
  const save = event => {
    event.preventDefault();
    run(async () => {
      await api.post(`prospects/${editor.contact.id}/save-draft/`, { subject: editor.subject, body: editor.body, to_email: editor.to_email });
      setEditor(null);
      setNotice('Draft saved in Messages below. Review and approve it when ready.');
      await load();
      await onSaved?.();
    });
  };

  return <section className="card sender-card" aria-label="LinkedIn spreadsheet outreach">
    <div className="ctitle">Company research and spreadsheet outreach</div>
    <p className="csub">Analyze a company website directly. Website research and public competitor search work without Similarweb or Apollo.</p>
    <label className="fl" htmlFor="research-website">Company website to analyze</label>
    <input id="research-website" className="fi" value={website} onChange={event => setWebsite(event.target.value)} placeholder="https://company.com" maxLength={500} />
    <button type="button" className="bp" disabled={busy || !website.trim()} onClick={() => run(async () => {
      const { data } = await api.post('prospects/research/', { website });
      setInsights({ report: data });
    })}>{busy ? 'Working…' : 'Analyze company website'}</button>
    <p className="csub">Upload Excel (.xlsx) or CSV with a linkedin_url column, up to 500 rows / 5 MB. Optional: name, title, company, website, email, country (two-letter code). No LinkedIn password needed.</p>
    <p className="csub">Website research: built in · AI drafts: {providers.ai ? 'Configured' : 'API key needed'} · Optional Apollo enrichment: {providers.apollo ? 'Configured' : 'Not connected'}. Public research does not require Apollo.</p>
    <label className="fl" htmlFor="prospect-file">Contact spreadsheet</label>
    <input id="prospect-file" type="file" accept=".xlsx,.csv" disabled={busy} onChange={upload} />
    {notice && <p role="status" style={{ overflowWrap: 'anywhere' }}>{notice}</p>}
    {preview && <div>
      <p>{preview.rows.length} valid contacts. {preview.errors.length} rows skipped.</p>
      {preview.errors.map((item, index) => <p key={index} className="csub">Row {item.row}: {item.error}</p>)}
      <div style={{ maxHeight: 180, overflow: 'auto' }}>{preview.rows.map(row => <p className="csub" key={row.linkedin_url}>{row.name || row.linkedin_url} {row.company}</p>)}</div>
      <button className="bp" type="button" disabled={busy || !preview.rows.length} onClick={confirm}>Confirm import</button>
      <button className="bs" type="button" disabled={busy} onClick={() => setPreview(null)}>Discard preview</button>
    </div>}
    <label className="fl" htmlFor="prospect-sender">Your name and business</label>
    <input id="prospect-sender" className="fi" maxLength={200} value={sender} onChange={event => setSender(event.target.value)} />
    <label className="fl" htmlFor="prospect-offer">Your offer and call to action</label>
    <textarea id="prospect-offer" className="ta" maxLength={3000} value={offer} onChange={event => setOffer(event.target.value)} placeholder="What you offer, who it helps, and what reply you want" />
    <p className="csub">Drafts use imported and enriched facts. Check accuracy before saving. Email domain checks do not guarantee that a mailbox exists. Nothing sends from this panel.</p>
    <div style={{ maxHeight: 480, overflow: 'auto' }}>
      {!contacts.length && <p className="csub">No imported contacts yet.</p>}
      {contacts.map(contact => {
        const facts = { ...contact.uploaded, ...contact.enrichment };
        return <div className="rb" key={contact.id}>
          <a href={contact.linkedin_url} target="_blank" rel="noopener noreferrer">{facts.name || contact.linkedin_url}</a>
          <p className="csub">{facts.title} {facts.company} · {facts.email || 'No email found'} · Email status: {facts.email_status || 'not verified'}</p>
          <p className="csub">{contact.enrichment_status} {contact.note}{contact.checked_at ? ` · Checked ${new Date(contact.checked_at).toLocaleString()}` : ''}</p>
          <label className="fl" htmlFor={`company-website-${contact.id}`}>Company website for {facts.name || 'this contact'}</label>
          <input id={`company-website-${contact.id}`} className="fi" maxLength={500} value={contactWebsites[contact.id] ?? facts.website ?? ''} onChange={event => setContactWebsites({ ...contactWebsites, [contact.id]: event.target.value })} placeholder="https://company.com" />
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {providers.apollo && <button type="button" className="bs" disabled={busy} onClick={() => act(contact, 'enrich')}>Enrich with Apollo (optional)</button>}
            <button type="button" className="bs" disabled={busy || !(contactWebsites[contact.id] || facts.website)} onClick={() => act(contact, 'research')}>Research company</button>
            <button type="button" className="bs" disabled={busy || !providers.ai || !offer.trim() || !sender.trim() || !!contact.message_id} onClick={() => act(contact, 'draft')}>{contact.message_id ? 'Draft already saved' : 'Generate draft'}</button>
            {contact.traffic?.source === 'public_website' && <button type="button" className="bs" onClick={() => setInsights({ report: contact.traffic, contactId: contact.id })}>View insights</button>}
          </div>
        </div>;
      })}
    </div>
    {insights && <div className="rb">
      <ResearchReport report={insights.report} />
      <label className="fl" htmlFor="competitor-query">Competitor category or service</label>
      <input id="competitor-query" className="fi" maxLength={200} placeholder="e.g. accounting software for small businesses" value={competitorQuery} onChange={event => setCompetitorQuery(event.target.value)} />
      <button className="bs" type="button" disabled={busy || !competitorQuery.trim()} onClick={() => run(async () => {
        const { data } = await api.post(insights.contactId ? `prospects/${insights.contactId}/competitors/` : 'prospects/research/', { website: insights.report.website, query: competitorQuery });
        setInsights({ ...insights, report: insights.contactId ? data.traffic : { ...insights.report, ...data } });
        if (insights.contactId) await load();
      })}>Find potential competitors</button>
      <button className="bs" type="button" onClick={() => setInsights(null)}>Close insights</button>
    </div>}
    {editor && <form onSubmit={save} className="rb">
      <strong>Review draft for {editor.contact.uploaded.name || editor.contact.linkedin_url}</strong>
      <label className="fl" htmlFor="prospect-recipient">Recipient email</label>
      <select id="prospect-recipient" className="fi" required value={editor.to_email} onChange={event => setEditor({ ...editor, to_email: event.target.value })}>
        <option value="">Choose an available business email</option>
        {[...new Set([editor.contact.enrichment.email, editor.contact.uploaded.email, ...(editor.contact.traffic?.public_emails || []).map(item => item.email)].filter(Boolean))].map(email => <option key={email} value={email}>{email}</option>)}
      </select>
      <p className="csub">Check the recipient: a public company address may reach a shared inbox rather than this individual.</p>
      <label className="fl" htmlFor="prospect-subject">Draft subject</label>
      <input id="prospect-subject" className="fi" required maxLength={200} value={editor.subject} onChange={event => setEditor({ ...editor, subject: event.target.value })} />
      <label className="fl" htmlFor="prospect-body">Draft message</label>
      <textarea id="prospect-body" className="ta" required maxLength={10000} style={{ minHeight: 220 }} value={editor.body} onChange={event => setEditor({ ...editor, body: event.target.value })} />
      <button className="bp" disabled={busy}>Save reviewed draft</button>
      <button className="bs" type="button" disabled={busy} onClick={() => setEditor(null)}>Discard draft</button>
    </form>}
  </section>;
}
