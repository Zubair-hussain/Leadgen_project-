import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

const { api } = vi.hoisted(() => ({ api: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../../services/api', () => ({ default: api }));
import ProspectImport from './ProspectImport';

const contact = { id: 1, linkedin_url: 'https://www.linkedin.com/in/alex', uploaded: { name: 'Alex', email: 'alex@example.com' }, enrichment: {}, traffic: {}, enrichment_status: 'not_enriched' };
beforeEach(() => {
  api.get.mockReset();
  api.post.mockReset();
  api.get.mockResolvedValue({ data: { results: [contact], providers: { apollo: true, similarweb: true, ai: true } } });
});

describe('Spreadsheet outreach', () => {
  it('previews before confirming and does not enrich automatically', async () => {
    api.post.mockResolvedValueOnce({ data: { rows: [contact.uploaded], errors: [{ row: 3, error: 'Invalid URL' }] } })
      .mockResolvedValueOnce({ data: { created: 1, duplicates: 0 } });
    render(<ProspectImport />);
    await screen.findByText('Alex');
    await userEvent.upload(screen.getByLabelText('Contact spreadsheet'), new File(['linkedin_url\nhttps://linkedin.com/in/alex'], 'contacts.csv', { type: 'text/csv' }));
    expect(await screen.findByText('1 valid contacts. 1 rows skipped.')).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole('button', { name: 'Confirm import' }));
    await screen.findByText('Imported 1 contacts; 0 duplicates skipped.');
    expect(api.post).toHaveBeenLastCalledWith('prospects/', { rows: [contact.uploaded] });
  });

  it('generates an editable preview and saves the edited draft without approving', async () => {
    const onSaved = vi.fn();
    api.post.mockResolvedValueOnce({ data: { subject: 'Idea', body: 'Hi Alex' } }).mockResolvedValueOnce({ data: { id: 9 } });
    render(<ProspectImport onSaved={onSaved} />);
    await screen.findByText('Alex');
    await userEvent.type(screen.getByLabelText('Your name and business'), 'Sam');
    await userEvent.type(screen.getByLabelText('Your offer and call to action'), 'Website design');
    await userEvent.click(screen.getByRole('button', { name: 'Generate draft' }));
    const subject = await screen.findByLabelText('Draft subject');
    await userEvent.clear(subject);
    await userEvent.type(subject, 'Edited idea');
    expect(api.post).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole('button', { name: 'Save reviewed draft' }));
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(api.post).toHaveBeenLastCalledWith('prospects/1/save-draft/', { subject: 'Edited idea', body: 'Hi Alex', to_email: 'alex@example.com' });
    expect(api.post.mock.calls.some(([url]) => url.includes('approve'))).toBe(false);
  });

  it('shows API errors and disables missing providers', async () => {
    api.get.mockResolvedValue({ data: { results: [contact], providers: {} } });
    render(<ProspectImport />);
    await screen.findByText('Alex');
    expect(screen.queryByRole('button', { name: /Enrich with Apollo/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Generate draft' })).toBeDisabled();
    api.post.mockRejectedValue({ response: { data: { error: 'Invalid file' } } });
    await userEvent.upload(screen.getByLabelText('Contact spreadsheet'), new File(['bad'], 'contacts.csv', { type: 'text/csv' }));
    expect(await screen.findByRole('status')).toHaveTextContent('Invalid file');
  });

  it('researches a website and finds competitor candidates without provider keys', async () => {
    api.get.mockResolvedValue({ data: { results: [], providers: {} } });
    api.post.mockResolvedValueOnce({ data: { source: 'public_website', website: 'https://company.com/', title: 'Company',
      industry_signals: ['Software'], technologies: ['Next.js'], public_emails: [], sources: [] } })
      .mockResolvedValueOnce({ data: { competitor_search: { note: 'Search candidates need your review.', results: [{ title: 'Other company', url: 'https://other.com/', snippet: 'Accounting software' }] } } });
    render(<ProspectImport />);
    await userEvent.type(screen.getByLabelText('Company website to analyze'), 'company.com');
    await userEvent.click(screen.getByRole('button', { name: 'Analyze company website' }));
    expect(await screen.findByText('Industry signals: Software')).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('Competitor category or service'), 'accounting software');
    await userEvent.click(screen.getByRole('button', { name: 'Find potential competitors' }));
    expect(await screen.findByRole('link', { name: 'Other company' })).toHaveAttribute('href', 'https://other.com/');
    expect(api.post).toHaveBeenNthCalledWith(1, 'prospects/research/', { website: 'company.com' });
    expect(screen.getByText(/Visitor counts, audience/)).toBeInTheDocument();
  });
});
