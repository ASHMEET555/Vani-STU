import type { ScenarioMap } from '../lib/brief'

interface ScenarioPickerProps {
  scenarios: ScenarioMap
  selectedId: string
  onSelect: (id: string) => void
}

export default function ScenarioPicker({ scenarios, selectedId, onSelect }: ScenarioPickerProps) {
  const entries = Object.values(scenarios)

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
            className={`flex h-full flex-col justify-between rounded-xl border p-4 text-left transition-colors ${
              selected ? 'border-sage bg-[#E4DFD6]' : 'border-line bg-[#E4DFD6]/80 hover:bg-[#D8D1C5]'
            }`}
          >
            <span className="text-sm font-medium text-[#2B2A28]">{scenario.title}</span>
            <span className="mt-2 font-mono text-xs text-[#4A4640]">
              {scenario.duration_sec ? `${scenario.duration_sec.toFixed(2)} s` : 'Audio missing'}
            </span>
          </button>
        )
      })}
    </div>
  )
}
