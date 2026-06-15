import { useState } from 'react';

interface Props {
  onCreated: (code: string) => void;
}

export default function CreateLink({ onCreated }: Props) {
  const [longUrl, setLongUrl] = useState('');
  const [alias, setAlias] = useState('');
  const [campaign, setCampaign] = useState('');
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);

    const res = await fetch('/api/shorten', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        long_url: longUrl,
        custom_alias: alias || null,
        campaign_tag: campaign || null,
      }),
    });

    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || 'Error creating short URL');
      return;
    }

    const data = await res.json();
    setResult(data.short_url);
    onCreated(data.short_code);
  };

  return (
    <div>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12, marginBottom: 24 }}>
        <input
          type="url"
          placeholder="Long URL (https://...)"
          value={longUrl}
          onChange={(e) => setLongUrl(e.target.value)}
          required
          style={{ padding: 8 }}
        />
        <input
          type="text"
          placeholder="Custom alias (optional)"
          value={alias}
          onChange={(e) => setAlias(e.target.value)}
          style={{ padding: 8 }}
        />
        <input
          type="text"
          placeholder="Campaign tag (optional)"
          value={campaign}
          onChange={(e) => setCampaign(e.target.value)}
          style={{ padding: 8 }}
        />
        <button type="submit" style={{ padding: 8, cursor: 'pointer' }}>
          Shorten
        </button>
      </form>
      {result && <div>Short URL: <a href={result} target="_blank"><strong>{result}</strong></a></div>}
      {error && <div style={{ color: 'red' }}>{error}</div>}
    </div>
  );
}
