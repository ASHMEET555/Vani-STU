import type { ScenarioMap, SourcesFile } from '../lib/brief'

interface ScenarioPickerProps {
  scenarios: ScenarioMap
  sources?: SourcesFile
  selectedId: string
  onSelect: (id: string) => void
}

export default function ScenarioPicker({ scenarios, sources, selectedId, onSelect }: ScenarioPickerProps) {
  const entries = Object.values(scenarios)
  const missing = sources?.missing_scenarios ?? []

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" data-testid="scenario-picker">
      {entries.map((scenario) => {
        const selected = scenario.scenario_id === selectedId
        return (
          <button
            key={scenario.scenario_id}
            type="button"
            onClick={() => onSelect(scenario.scenario_id)}
            data-testid={`scenario-btn-${scenario.scenario_id}`}
            aria-pressed={selected}
            className={`rise flex h-full flex-col rounded-xl border p-4 text-left transition-colors ${
              selected ? 'border-sage bg-panel' : 'border-line bg-panel/60 hover:border-sage/60'
            }`}
          >
            <span className="text-sm font-medium text-ink">{scenario.title}</span>
            <span className="mt-1.5 flex-1 text-sm leading-snug text-ink-muted">{scenario.description}</span>
            <span className="mt-3 font-mono text-[11px] leading-relaxed text-ink-faint">
              audio: {scenario.audio_source}
              <span className="block">
                {scenario.duration_sec.toFixed(3)} s · {scenario.sample_rate_hz} Hz · {scenario.scenario_id}.wav
              </span>
            </span>
          </button>
        )
      })}

      {missing.map((item) => (
        <div
          key={item.scenario_id}
          data-testid={`scenario-unavailable-${item.scenario_id}`}
          aria-disabled="true"
          className="flex h-full flex-col rounded-xl border border-dashed border-line-strong bg-canvas p-4 text-ink-faint"
        >
          <span className="text-sm font-medium">{item.scenario_id}</span>
          <span className="mt-1.5 flex-1 text-sm leading-snug">not available</span>
          <span className="mt-3 font-mono text-[11px] leading-relaxed">
            {item.note}
            <span className="block">referenced by {item.referenced_by}</span>
          </span>
        </div>
      ))}
    </div>
  )
}
