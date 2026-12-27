import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import api, { downloadFile } from '../services/api';
import React, { useEffect, useState, useRef } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';

import { Download } from 'lucide-react';

export default function FeeInfo() {
  const request = useRef(0);
  const [history, setHistory] = useState(null);
  const [error, setError] = useState("");
  const [fees, setFees] = useState([]);
  const list = useListPage(fees);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    firstPage('/fees')
      .then(setFees)
      .catch(() => setError("Could not load fee statements."))
      .finally(() => setLoading(false));
  }, []);

  async function showHistory(feeId) {
    const id = ++request.current;
    setError("");
    setHistory(null);
    try {
      const { data } = await api.get(`/fees/${feeId}/payments`);
      if (id === request.current) setHistory({feeId, data});
    } catch { if (id === request.current) setError('Could not load payment history.'); }
  }
  const handleDownloadReceipt = feeId => downloadFile(`/fees/${feeId}/receipt`, 'fee-receipt.pdf')
    .catch(() => setError('Could not download the receipt.'));

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving bursar ledger records..." /></PageContainer>;

  return (
    <PageContainer>
      {error && <p role="alert" className="text-rose-700">{error}</p>}
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Accounts & Finance</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Tuition & Fee Ledger
        </h1>
        <p className="text-xs text-slate-400">
          Academic dues, verified semester clearances, and downloadable payment receipts
        </p>
      </div>

      <Card
        title="Payment History & Statement"
        subtitle="Official ledger statement across active and past semesters"
      >
        <div>
          <ListControls list={list} />
          {!list.items.length && !error && <p>No matching statements.</p>}
          <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Semester</th>
                <th className="py-3 px-4">Academic Year</th>
                <th className="py-3 px-4">Tuition Total</th>
                <th className="py-3 px-4">Settled Amount</th>
                <th className="py-3 px-4">Balance Due</th>
                <th className="py-3 px-4">Payment Date</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Statement</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {list.items.map((f) => (
                <tr key={f.id} className="hover:bg-slate-50/80 transition-colors">
                  <td className="py-3 px-4 font-semibold text-slate-900">Semester {f.semester_number}</td>
                  <td className="py-3 px-4 text-slate-600">{f.academic_year}</td>
                  <td className="py-3 px-4 font-mono font-medium text-slate-900">₹{f.total_fee.toLocaleString()}</td>
                  <td className="py-3 px-4 font-mono font-medium text-emerald-700">₹{f.amount_paid.toLocaleString()}</td>
                  <td className="py-3 px-4 font-mono text-slate-600">₹{f.remaining_due.toLocaleString()}</td>
                  <td className="py-3 px-4 text-slate-500">{f.payment_date || 'N/A'}</td>
                  <td className="py-3 px-4">
                    <span className={`text-xs font-medium ${
                      f.payment_status === 'PAID' ? 'text-emerald-700' : 'text-amber-700'
                    }`}>
                      {f.payment_status}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    {f.receipt_number && f.payment_date && f.amount_paid > 0 ? <button
                      onClick={() => handleDownloadReceipt(f.id)}
                      className="inline-flex items-center space-x-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded-lg text-xs font-medium transition"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Latest receipt</span>
                    </button> : <span className="text-slate-500">—</span>}
                    <button type="button" className="ml-2 underline" onClick={() => showHistory(f.id)}>History</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </div>
      </Card>
      {history && <Card title={`Individual payments · Statement #${history.feeId}`}>
        {history.data.length ? <ul className="space-y-2">{history.data.map(payment => <li key={payment.id} className="text-sm">
          {payment.date} · {payment.mode} · ₹{Number(payment.amount).toFixed(2)} · Balance ₹{Number(payment.balance).toFixed(2)}
          <button className="ml-3 underline" onClick={() => downloadFile(`/fees/payments/${payment.id}/receipt`, 'fee-receipt.pdf')
            .catch(() => setError('Could not download this receipt.'))}>Download PDF</button>
        </li>)}</ul> : <p>No individual payments recorded.</p>}
      </Card>}
    </PageContainer>
  );
}
