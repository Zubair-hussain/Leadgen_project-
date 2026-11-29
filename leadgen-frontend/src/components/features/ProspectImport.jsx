'use client';

import React, { useEffect, useState } from 'react';
import api from '../../services/api';

const errorText = error => {
  const data = error.response?.data;
  return typeof data === 'string' ? data : data?.error || data?.detail || (data ? JSON.stringify(data) : 'Request failed. Please retry.');
};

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
    const { data } = await api.post(`prospects/${contact.id}/${action}/`, action === 'draft' ? { offer, sender } : {});
    if (action === 'draft') setEditor({ ...data, contact });
    else {
      if (action === 'research') setInsights(data);
      await load();
    }
  });
  const save = event => {
    event.preventDefault();
    run(async () => {
      await api.post(`prospects/${editor.contact.id}/save-draft/`, { subject: editor.subject, body: editor.body });
      setEditor(null);
      setNotice('Draft saved in Messages below. Review and approve it when ready.');
      await load();
      await onSaved?.();
    });
  };

  return <section className="card sender-card" aria-label="LinkedIn spreadsheet outreach">
    <div className="ctitle">LinkedIn spreadsheet outreach</div>
    <p className="csub">Upload Excel (.xlsx) or CSV with a linkedin_url column, up to 500 rows / 5 MB. Optional: name, title, company, website, email, country (two-letter code). No LinkedIn password needed.</p>
    <p className="csub">Apollo: {providers.apollo ? 'Configured' : 'API key needed'} · Similarweb: {providers.similarweb ? 'Configured' : 'API key needed'} · AI drafts: {providers.ai ? 'Configured' : 'API key needed'}. Enrichment and research may use paid provider credits.</p>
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
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            <button type="button" className="bs" disabled={busy || !providers.apollo} onClick={() => act(contact, 'enrich')}>Enrich contact</button>
            <button type="button" className="bs" disabled={busy || !providers.similarweb || !facts.website} onClick={() => act(contact, 'research')}>Research traffic</button>
            <button type="button" className="bs" disabled={busy || !providers.ai || !offer.trim() || !sender.trim() || !!contact.message_id} onClick={() => act(contact, 'draft')}>{contact.message_id ? 'Draft already saved' : 'Generate draft'}</button>
            {!!contact.traffic?.source && <button type="button" className="bs" onClick={() => setInsights(contact)}>View insights</button>}
          </div>
        </div>;
      })}
    </div>
    {insights && <div className="rb">
      <strong>Company insights</strong>
      <p className="csub">{insights.enrichment.company} · {insights.enrichment.industry} · Employees: {insights.enrichment.employees ?? 'Unknown'}</p>
      <p className="csub">{insights.traffic.domain} · Worldwide monthly traffic estimates from Similarweb · {insights.traffic.month}</p>
      {(insights.traffic.visits || []).map((entry, index) => <p key={index}>{entry.date}: {Number(entry.visits).toLocaleString()} estimated visits</p>)}
      {!insights.traffic.visits?.length && <p>No traffic data available for this domain and month.</p>}
      <button className="bs" type="button" onClick={() => setInsights(null)}>Close insights</button>
    </div>}
    {editor && <form onSubmit={save} className="rb">
      <strong>Review draft for {editor.contact.uploaded.name || editor.contact.linkedin_url}</strong>
      <label className="fl" htmlFor="prospect-subject">Draft subject</label>
      <input id="prospect-subject" className="fi" required maxLength={200} value={editor.subject} onChange={event => setEditor({ ...editor, subject: event.target.value })} />
      <label className="fl" htmlFor="prospect-body">Draft message</label>
      <textarea id="prospect-body" className="ta" required maxLength={10000} style={{ minHeight: 220 }} value={editor.body} onChange={event => setEditor({ ...editor, body: event.target.value })} />
      <button className="bp" disabled={busy}>Save reviewed draft</button>
      <button className="bs" type="button" disabled={busy} onClick={() => setEditor(null)}>Discard draft</button>
    </form>}
  </section>;
}
