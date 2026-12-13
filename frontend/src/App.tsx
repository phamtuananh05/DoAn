import { useState } from 'react'
import { RouterProvider } from 'react-router'
import { AuthProvider } from './auth/AuthProvider'
import { createAppRouter } from './router'

function App() {
  const [router] = useState(createAppRouter)
  return (
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  )
}

export default App
