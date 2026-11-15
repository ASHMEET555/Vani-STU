const SIX_LIMITATIONS = [
  {
    title: 'Validation target missed',
    sentence: 'Best premature rate was 17.2%, missing the 10% or lower calibration target.',
  },
  {
    title: 'One test voice',
    sentence: 'All test speech came from one synthetic speaker voice.',
  },
  {
    title: 'Real speech',
    sentence: 'Measured 69.2% frame accuracy across 50 real unscripted recordings.',
  },
  {
    title: 'Barge-in not measured on test split',
    sentence: 'Barge-in metrics were not evaluated on the held-out test split.',
  },
  {
    title: 'Horn filter tuned on demo clip',
    sentence: 'Horn filter was tuned on the demo clip; other ambient noises remain unverified.',
  },
  {
    title: 'Pre-registered gate failed',
    sentence: 'STU alone scored 0.50 against a 0.05 target; text rules handle pauses.',
  },
]

export default function Limitations() {
  return (
    <div data-testid="limitations-list" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {SIX_LIMITATIONS.map((item, index) => (
        <article
          key={item.title}
          data-testid={`limitation-item-${index + 1}`}
          className="flex flex-col rounded-xl border border-line bg-[#E4DFD6] p-4 text-[#2B2A28] transition-colors hover:bg-[#D8D1C5]"
        >
          <strong className="text-sm font-semibold">{item.title}</strong>
          <p className="mt-2 text-xs leading-relaxed text-[#4A4640]">{item.sentence}</p>
        </article>
      ))}
    </div>
  )
}
