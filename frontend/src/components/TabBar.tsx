export type TabId = 'home' | 'earn' | 'premium' | 'withdraw' | 'profile'

const TABS: { id: TabId; label: string; icon: string }[] = [
  { id: 'home', label: 'Home', icon: '🏠' },
  { id: 'earn', label: 'Earn', icon: '🎬' },
  { id: 'premium', label: 'Premium', icon: '👑' },
  { id: 'withdraw', label: 'Withdraw', icon: '💸' },
  { id: 'profile', label: 'Profile', icon: '👤' },
]

interface Props {
  active: TabId
  onChange: (tab: TabId) => void
}

export default function TabBar({ active, onChange }: Props) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 mx-auto w-full max-w-lg">
      <div className="glass-strong mx-3 mb-3 flex items-stretch justify-between rounded-3xl px-1 py-1.5 shadow-glass">
        {TABS.map((tab) => {
          const isActive = tab.id === active
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => onChange(tab.id)}
              className={`flex flex-1 flex-col items-center gap-0.5 rounded-2xl px-1 py-2 text-[11px] font-semibold transition-all ${
                isActive
                  ? 'bg-cyan-500/20 text-cyan-300 shadow-glow'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
              aria-current={isActive ? 'page' : undefined}
            >
              <span className="text-lg leading-none" aria-hidden>
                {tab.icon}
              </span>
              {tab.label}
            </button>
          )
        })}
      </div>
    </nav>
  )
}
