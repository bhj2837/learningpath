'use client'
import { useEffect, useState } from 'react'
import Link from 'next/link'

const LOADING_MESSAGES = [
  '🤖 AI가 목표를 분석하고 있어요...',
  '📚 최적의 학습 순서를 설계 중이에요...',
  '🎯 주차별 커리큘럼을 구성하고 있어요...',
  '🔗 학습 자료를 선별하고 있어요...',
  '✅ 체크리스트를 작성하고 있어요...',
  '🎉 거의 완성됐어요! 조금만 기다려주세요...',
]

/** 백그라운드 생성이 끝나기를 기다리는 동안 보여주는 화면 */
export function GeneratingScreen({ roadmap }) {
  const [step, setStep] = useState(0)

  useEffect(() => {
    const interval = setInterval(() => {
      setStep((i) => Math.min(i + 1, LOADING_MESSAGES.length - 1))
    }, 6000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-50 to-purple-50 flex items-center justify-center px-6">
      <div role="status" aria-live="polite" className="text-center max-w-sm">
        <div aria-hidden="true" className="relative w-24 h-24 mx-auto mb-8">
          <div className="absolute inset-0 rounded-full border-4 border-indigo-200" />
          <div className="absolute inset-0 rounded-full border-4 border-indigo-600 border-t-transparent animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center text-3xl">🤖</div>
        </div>
        <h1 className="text-xl font-bold text-gray-900 mb-3">로드맵 생성 중</h1>
        <p className="text-gray-500 text-sm leading-relaxed mb-2">{LOADING_MESSAGES[step]}</p>
        <p className="text-xs text-gray-400">
          보통 30초~1분 걸려요. 이 화면을 떠나도 생성은 계속됩니다.
        </p>
        <div className="mt-6 bg-white rounded-2xl p-4 border border-indigo-100">
          <p className="text-sm text-gray-600 font-medium">&ldquo;{roadmap.goal}&rdquo;</p>
          <div className="flex gap-2 mt-2 justify-center flex-wrap">
            <span className="badge bg-indigo-100 text-indigo-700">{roadmap.category}</span>
            <span className="badge bg-purple-100 text-purple-700">{roadmap.duration_weeks}주</span>
            <span className="badge bg-blue-100 text-blue-700">{roadmap.current_level}</span>
          </div>
        </div>
        <Link href="/dashboard" className="inline-block mt-6 text-sm text-indigo-600 hover:underline">
          대시보드로 돌아가기
        </Link>
      </div>
    </div>
  )
}

/** 생성에 실패했을 때: 원인과 재시도 버튼 */
export function GenerationFailedScreen({ roadmap, onRetry, retrying, error }) {
  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-6">
      <div className="card text-center max-w-md w-full">
        <div aria-hidden="true" className="text-5xl mb-4">😥</div>
        <h1 className="text-xl font-bold text-gray-900 mb-2">로드맵을 만들지 못했어요</h1>
        <p className="text-sm text-gray-500 mb-1">&ldquo;{roadmap.goal}&rdquo;</p>
        <p className="text-sm text-red-600 mb-6">
          {roadmap.generation_error || '알 수 없는 오류가 발생했습니다.'}
        </p>
        {error && (
          <p role="alert" className="text-sm text-red-600 mb-4">
            {error}
          </p>
        )}
        <div className="flex gap-3 justify-center">
          <button
            type="button"
            onClick={onRetry}
            disabled={retrying}
            className="btn-primary disabled:opacity-60"
          >
            {retrying ? '요청 중...' : '다시 시도'}
          </button>
          <Link href="/dashboard" className="btn-secondary">
            대시보드
          </Link>
        </div>
      </div>
    </div>
  )
}
