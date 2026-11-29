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
    expect(api.post).toHaveBeenLastCalledWith('prospects/1/save-draft/', { subject: 'Edited idea', body: 'Hi Alex' });
    expect(api.post.mock.calls.some(([url]) => url.includes('approve'))).toBe(false);
  });

  it('shows API errors and disables missing providers', async () => {
    api.get.mockResolvedValue({ data: { results: [contact], providers: {} } });
    render(<ProspectImport />);
    expect(await screen.findByRole('button', { name: 'Enrich contact' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Generate draft' })).toBeDisabled();
    api.post.mockRejectedValue({ response: { data: { error: 'Invalid file' } } });
    await userEvent.upload(screen.getByLabelText('Contact spreadsheet'), new File(['bad'], 'contacts.csv', { type: 'text/csv' }));
    expect(await screen.findByRole('status')).toHaveTextContent('Invalid file');
  });
});
