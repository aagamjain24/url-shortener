import { useState } from 'react';
import CreateLink from './components/CreateLink';
import AnalyticsDashboard from './components/AnalyticsDashboard';

export default function App() {
  const [currentCode, setCurrentCode] = useState<string | null>(null);

  return (
    <div style={{ maxWidth: 900, margin: '0 auto', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <h1>URL Shortener</h1>
      <CreateLink onCreated={(code) => setCurrentCode(code)} />
      {currentCode && <AnalyticsDashboard shortCode={currentCode} />}
    </div>
  );
}
