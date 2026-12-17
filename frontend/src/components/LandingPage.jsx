import { Flower2, Mic, Sparkles, Languages, TrendingUp, ArrowRight } from 'lucide-react';

export default function LandingPage({ onGetStarted }) {
  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute inset-x-0 -top-40 -z-10 flex justify-center">
        <div className="h-96 w-[44rem] rounded-full bg-purple-700/20 blur-3xl" />
      </div>

      <div className="mx-auto max-w-5xl px-4 py-16 sm:py-24">
        <div className="text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-purple-500/30 bg-purple-950/60 px-4 py-1.5 text-sm font-medium text-purple-200">
            <Flower2 className="h-4 w-4 text-purple-400" />
            Personal English Speaking Studio
          </span>
          <h1 className="mt-7 text-4xl font-bold tracking-tight text-white sm:text-6xl">
            Speak clearly,{' '}
            <span className="bg-gradient-to-r from-purple-400 via-violet-300 to-white bg-clip-text text-transparent">
              without the fear of getting it wrong
            </span>
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-lg leading-relaxed text-purple-100/70">
            SpeakBloom listens to your natural voice—even when you mix Hindi and English—and
            adapts its guidance in real time to how you actually sound, helping you refine your
            words without judgment.
          </p>

          <div className="mt-10 flex items-center justify-center">
            <button
              onClick={onGetStarted}
              className="inline-flex items-center gap-2.5 rounded-xl bg-purple-600 px-8 py-4 text-base font-semibold text-white shadow-xl shadow-purple-600/30 transition hover:bg-purple-500 cursor-pointer"
            >
              Start Your Session
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="mt-20 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              icon: Mic,
              title: 'Voice-First Coaching',
              desc: 'Record naturally. Feedback responds to your pace, pauses, and phrasing—never a generic script.',
            },
            {
              icon: Languages,
              title: 'Hindi-English Bridge',
              desc: 'Think and speak freely with code-switching; we help bridge your ideas into natural English.',
            },
            {
              icon: Sparkles,
              title: 'Zero-Judgment Reframing',
              desc: 'Instead of red marks, see what landed well and one smooth upgrade you can say right away.',
            },
            {
              icon: TrendingUp,
              title: 'Growth That Blooms',
              desc: 'Track your voice gaining clarity and flow across sessions at your own rhythm.',
            },
          ].map((item) => (
            <div
              key={item.title}
              className="rounded-2xl border border-purple-500/20 bg-[#110a1d]/90 p-6 transition hover:border-purple-400/40"
            >
              <div className="inline-flex rounded-xl bg-purple-600/20 p-2.5 text-purple-300">
                <item.icon className="h-5 w-5" />
              </div>
              <h3 className="mt-4 font-semibold text-white">{item.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-purple-100/65">{item.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
