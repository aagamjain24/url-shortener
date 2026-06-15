import { useEffect, useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend,
} from 'recharts';

interface Analytics {
  short_code: string;
  total_clicks: number;
  clicks_over_time: { date: string; clicks: number }[];
  top_countries: { country: string; count: number }[];
  top_devices: { device: string; count: number }[];
  top_referrers: { referrer: string; count: number }[];
}

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#A28DFF', '#FF6B6B'];

interface Props {
  shortCode: string;
}

export default function AnalyticsDashboard({ shortCode }: Props) {
  const [data, setData] = useState<Analytics | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetch(`/api/analytics/${shortCode}`)
      .then((r) => r.json())
      .then(setData)
      .finally(() => setLoading(false));
  }, [shortCode]);

  if (loading) return <div>Loading analytics...</div>;
  if (!data) return <div>No analytics available.</div>;

  return (
    <div>
      <h2>Analytics for /{shortCode}</h2>
      <p><strong>Total Clicks:</strong> {data.total_clicks}</p>

      <h3>Clicks Over Time</h3>
      <ResponsiveContainer width="100%" height={250}>
        <BarChart data={data.clicks_over_time}>
          <XAxis dataKey="date" />
          <YAxis />
          <Tooltip />
          <Bar dataKey="clicks" fill="#0088FE" />
        </BarChart>
      </ResponsiveContainer>

      <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap', marginTop: 24 }}>
        <div style={{ flex: 1, minWidth: 250 }}>
          <h3>Top Countries</h3>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie data={data.top_countries} dataKey="count" nameKey="country" cx="50%" cy="50%" outerRadius={70}>
                {data.top_countries.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div style={{ flex: 1, minWidth: 250 }}>
          <h3>Devices</h3>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie data={data.top_devices} dataKey="count" nameKey="device" cx="50%" cy="50%" outerRadius={70}>
                {data.top_devices.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
