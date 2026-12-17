import Nav from '../components/Nav'
import { SELLER, LEGAL_UPDATED, REFUND_DAYS } from '../data/legal'

export default function Refund() {
  return (
    <div className="min-h-screen bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6" data-testid="refund-page">
        <h1 className="text-2xl font-medium mb-1">Refund policy</h1>
        <p className="text-sm text-slate-600 mb-6">Last updated {LEGAL_UPDATED}.</p>
        <div className="space-y-6">
          <section>
            <h2 className="text-base font-medium mb-1">{REFUND_DAYS}-day money-back guarantee</h2>
            <p className="text-sm text-slate-700 mb-2">
              If Plus is not right for you, ask for a refund within {REFUND_DAYS} days of the payment and you get the full amount back. This applies to a first payment, a renewal and a 3-month pass.
            </p>
          </section>
          <section>
            <h2 className="text-base font-medium mb-1">How to ask</h2>
            <p className="text-sm text-slate-700 mb-2">
              Our order process is conducted by our online reseller Paddle.com, the Merchant of Record, which handles refunds and returns. Use the link in your Paddle receipt email, or write to {SELLER.email} from the address you paid with and we will pass it on. Refunds go back to the original payment method and usually arrive within 5 to 10 business days.
            </p>
          </section>
          <section>
            <h2 className="text-base font-medium mb-1">Cancelling a subscription</h2>
            <p className="text-sm text-slate-700 mb-2">
              You can cancel at any time in the customer portal linked from your account or in your Paddle receipt email. Cancelling stops future renewals; access continues until the end of the paid period. Cancelling does not by itself refund the current period; ask within the {REFUND_DAYS} days if you want that.
            </p>
          </section>
          <section>
            <h2 className="text-base font-medium mb-1">Your legal rights</h2>
            <p className="text-sm text-slate-700 mb-2">
              This policy comes in addition to the rights you have by law. Plus is digital content that starts immediately; see the Terms for how the 14-day statutory withdrawal right applies.
            </p>
          </section>
        </div>
      </main>
    </div>
  )
}
