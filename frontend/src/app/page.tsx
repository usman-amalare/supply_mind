import Link from "next/link";
import { Nav, Logo } from "@/components/marketing/Nav";
import { Dashboard, CoverBar } from "@/components/marketing/Dashboard";
import { Features } from "@/components/marketing/Features";

const steps = [
  ["Connect your information", "Bring in products, stock movements, sales and suppliers."],
  ["Analyse the signals", "The risk engine weighs stock, sales and supplier data."],
  ["See what needs attention", "Flagged products rise to the top."],
  ["Decide", "Review the evidence, then choose what to do."],
] as const;

export default function Page() {
  return (
    <div id="top">
      <Nav />
      <main>
        <section className="wrap pb-8 pt-20 text-center">
          <h1 className="mx-auto max-w-4xl text-balance text-4xl font-bold leading-[1.05] tracking-tight text-navy md:text-6xl">
            See inventory risks before they become business problems.
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-lg text-muted">
            SupplyMind helps businesses understand stock-out risks, monitor suppliers and make
            better-informed inventory decisions through connected operational data and explainable
            intelligence.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link className="btn" href="/sign-up">
              Get Started
            </Link>
            <a
              className="rounded-lg border border-line bg-white px-5 py-3 font-semibold hover:border-blue"
              href="#product"
            >
              Explore the Platform
            </a>
          </div>
          <Dashboard />
        </section>

        <section id="solutions" className="wrap grid gap-10 py-24 md:grid-cols-2">
          <h2 className="h2">
            Knowing what you have is not enough. Knowing what needs attention matters.
          </h2>
          <div className="grid gap-4">
            <div className="card">
              <h3 className="font-bold">A stock count says</h3>
              <p className="mt-2 text-2xl text-muted">42 bags of rice in store.</p>
            </div>
            <div className="card !border-blue !bg-tint">
              <h3 className="font-bold">Inventory intelligence asks</h3>
              <p className="mt-2 text-2xl">
                Will 6 days of cover last through a 14 day wait for more?
              </p>
            </div>
          </div>
        </section>

        <Features />

        <section id="how" className="bg-white py-24">
          <div className="wrap">
            <h2 className="h2">How it works</h2>
            <ol className="mt-10 grid gap-8 md:grid-cols-4">
              {steps.map(([title, detail], index) => (
                <li key={title} className="border-t-2 border-blue pt-4">
                  <span className="text-3xl font-bold text-blue">{index + 1}</span>
                  <h3 className="mt-3 font-bold">{title}</h3>
                  <p className="mt-2 text-muted">{detail}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="wrap grid items-center gap-10 py-24 md:grid-cols-2">
          <div>
            <h2 className="h2">From a number to a reason</h2>
            <p className="mt-4 text-muted">
              Each flagged product comes with the evidence behind it, so you can judge the finding
              for yourself.
            </p>
          </div>
          <article className="card shadow-xl shadow-navy/10">
            <p className="text-xs text-muted">Demo data</p>
            <div className="flex justify-between gap-3">
              <h3 className="text-xl font-bold">Parboiled rice, 50kg</h3>
              <span className="h-fit rounded-full bg-red-50 px-3 py-1 text-sm font-semibold text-red-700">
                High risk
              </span>
            </div>
            <dl className="my-5 grid grid-cols-2 gap-4">
              {(
                [
                  ["Current stock", "42 bags"],
                  ["Estimated cover", "6 days"],
                  ["Risk score (backend)", "82 / 100"],
                  ["Evidence", "Moderate"],
                ] as const
              ).map(([label, value]) => (
                <div key={label}>
                  <dt className="text-sm text-muted">{label}</dt>
                  <dd className="text-xl font-bold">{value}</dd>
                </div>
              ))}
            </dl>
            <CoverBar cover={6} lead={14} />
            <h4 className="mt-5 font-bold">Contributing factors</h4>
            <ul className="mt-1 list-disc pl-5 text-muted">
              <li>Lead time is longer than cover</li>
              <li>Recent sales are above their earlier level</li>
              <li>Limited sales history</li>
            </ul>
            <p className="mt-5 rounded-lg bg-tint p-4">
              <b>Suggested next action:</b> confirm availability and delivery date with your
              supplier before deciding on an order.
            </p>
          </article>
        </section>

        <section id="about" className="bg-navy py-24 text-white">
          <div className="wrap grid gap-10 md:grid-cols-2">
            <div>
              <h2 className="h2">Understand the signals. Know what to do next.</h2>
              <p className="mt-5 text-blue-100">
                SupplyMind&apos;s inventory engine calculates risk scores and quantities. An
                external AI model, accessed through the OpenAI API, explains those verified results
                in plain language and suggests actions. You remain in control of every purchasing
                and inventory decision.
              </p>
            </div>
            <ol className="space-y-3">
              {(
                [
                  ["Your data", "Stock, sales and supplier records"],
                  ["SupplyMind engine", "Calculates the numbers"],
                  ["External AI", "Explains the results"],
                  ["You", "Make the decision"],
                ] as const
              ).map(([title, detail]) => (
                <li key={title} className="rounded-xl border border-white/20 p-4">
                  <b>{title}</b>
                  <p className="text-blue-100">{detail}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="get-started" className="wrap py-24 text-center">
          <h2 className="h2">Make every inventory decision more informed.</h2>
          <p className="mx-auto mt-4 max-w-xl text-muted">
            Start with a clearer view of your stock, suppliers and risks.
          </p>
          <Link className="btn mt-8" href="/sign-up">
            Get Started
          </Link>
        </section>
      </main>

      <footer id="contact" className="border-t border-line bg-white py-14">
        <div className="wrap grid gap-8 text-sm sm:grid-cols-2 md:grid-cols-4">
          <div>
            <Logo />
            <p className="mt-3 text-muted">Inventory intelligence for better business decisions.</p>
          </div>
          {(
            [
              [
                "Product",
                [
                  ["Overview", "#product"],
                  ["How it works", "#how"],
                  ["Solutions", "#solutions"],
                ],
              ],
              [
                "Capabilities",
                [
                  ["Stock-out risk", "#product"],
                  ["Supplier intelligence", "#product"],
                  ["Alerts", "#product"],
                ],
              ],
            ] as const
          ).map(([heading, links]) => (
            <div key={heading}>
              <h3 className="font-bold">{heading}</h3>
              {links.map(([label, href]) => (
                <a key={label} href={href} className="mt-2 block text-muted">
                  {label}
                </a>
              ))}
            </div>
          ))}
          <div>
            <h3 className="font-bold">Company</h3>
            <a href="#about" className="mt-2 block text-muted">
              About
            </a>
            <Link href="/sign-in" className="mt-2 block text-muted">
              Sign in
            </Link>
            <p className="mt-2 text-muted">Contact: [email to be added]</p>
            <p className="mt-2 text-muted">Privacy: [page to be added]</p>
            <p className="mt-2 text-muted">Terms: [page to be added]</p>
          </div>
        </div>
        <p className="wrap mt-10 text-sm text-muted">© 2026 SupplyMind</p>
      </footer>
    </div>
  );
}
