import { useEffect, useState } from 'react'
import { getHealth } from './api/health'

type ConnectionState = 'checking' | 'ok' | 'error'

const stateLabel: Record<ConnectionState, string> = {
  checking: 'đang kiểm tra…',
  ok: 'hoạt động',
  error: 'không kết nối được',
}

const stateColor: Record<ConnectionState, string> = {
  checking: 'text-slate-500',
  ok: 'text-emerald-600',
  error: 'text-red-600',
}

// Trang tạm thời ở B01: kiểm tra kết nối tới backend qua proxy
function App() {
  const [state, setState] = useState<ConnectionState>('checking')

  useEffect(() => {
    getHealth()
      .then((data) => setState(data.status === 'ok' ? 'ok' : 'error'))
      .catch(() => setState('error'))
  }, [])

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
      <div className="w-full max-w-md rounded-xl bg-white p-6 text-center shadow-sm">
        <h1 className="text-2xl font-semibold text-slate-900">Nhà sách</h1>
        <p className="mt-2 text-slate-600">Hệ thống đang được khởi tạo.</p>
        <p className="mt-4 text-sm">
          Kết nối máy chủ: <span className={`font-medium ${stateColor[state]}`}>{stateLabel[state]}</span>
        </p>
      </div>
    </main>
  )
}

export default App
