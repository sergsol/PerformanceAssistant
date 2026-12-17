import { Link } from 'react-router-dom'
import Nav from '../components/Nav'
import BuyPlus from '../components/BuyPlus'
import { BILLING_ENABLED } from '../api/billing'
import { PLANS, FREE_FEATURES, PLUS_FEATURES, SELLER } from '../data/legal'

export default function Pricing() {
  return (
    <div className="min-h-screen bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6" data-testid="pricing-page">
        <h1 className="text-2xl font-medium mb-1">Pricing</h1>
        <p className="text-sm text-slate-600 mb-6">
          Performance Assistant is free to use. The Plus plan adds saved history and tools for tracking your growth over time.
        </p>
        <div className="grid sm:grid-cols-2 gap-4 mb-6">
          <section className="bg-white border border-slate-200 rounded p-4" data-testid="plan-free">
            <h2 className="text-base font-medium">Free</h2>
            <p className="text-lg mb-2">€0</p>
            <ul className="text-sm text-slate-700 list-disc pl-5 space-y-1">
              {FREE_FEATURES.map(f => <li key={f}>{f}</li>)}
            </ul>
          </section>
          <section className="bg-white border border-slate-200 rounded p-4" data-testid="plan-plus">
            <h2 className="text-base font-medium">Plus</h2>
            <p className="text-lg mb-2">from €6.99 / month</p>
            <ul className="text-sm text-slate-700 list-disc pl-5 space-y-1">
              {PLUS_FEATURES.map(f => <li key={f}>{f}</li>)}
            </ul>
          </section>
        </div>
        <h2 className="text-base font-medium mb-2">Plus options</h2>
        <table className="w-full text-sm bg-white border border-slate-200 rounded mb-3" data-testid="plans-table">
          <thead>
            <tr className="text-left text-slate-600">
              <th className="p-2">Option</th><th className="p-2">Price</th><th className="p-2">Terms</th>
            </tr>
          </thead>
          <tbody>
            {PLANS.map(p => (
              <tr key={p.id} className="border-t border-slate-200 align-top" data-testid={`plan-${p.id}`}>
                <td className="p-2 font-medium">{p.name}</td>
                <td className="p-2">{p.price} <span className="text-slate-500">({p.pln} in Poland)</span></td>
                <td className="p-2">{p.kind}. {p.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="text-sm text-slate-700 mb-2">
          Prices include VAT where it applies.{BILLING_ENABLED ? '' : ' Checkout for Plus is not open yet.'}
        </p>
        {BILLING_ENABLED && <BuyPlus />}
        <p className="text-sm text-slate-700" data-testid="pricing-consent">
          By buying Plus you accept the <Link className="underline" to="/terms">Terms</Link> and the{' '}
          <Link className="underline" to="/refund">Refund policy</Link>. Our order process is conducted by our online
          reseller Paddle.com. Paddle.com is the Merchant of Record for all our orders. Questions: {SELLER.email}.
        </p>
      </main>
    </div>
  )
}
