'use client'
import { useEffect } from 'react'
import Link from 'next/link'

/** 렌더링 중 예기치 못한 오류가 나면 흰 화면 대신 복구 수단을 보여준다 */
export default function GlobalError({ error, reset }) {
  useEffect(() => {
    console.error(error)
  }, [error])

  return (
    <main className="min-h-screen bg-gray-50 flex items-center justify-center px-6">
      <div className="text-center">
        <div aria-hidden="true" className="text-6xl mb-4">⚠️</div>
        <h1 className="text-2xl font-bold text-gray-900 mb-2">문제가 발생했어요</h1>
        <p className="text-gray-500 mb-6">잠시 후 다시 시도해주세요.</p>
        <div className="flex gap-3 justify-center">
          <button type="button" onClick={reset} className="btn-primary">
            다시 시도
          </button>
          <Link href="/dashboard" className="btn-secondary">
            대시보드
          </Link>
        </div>
      </div>
    </main>
  )
}
