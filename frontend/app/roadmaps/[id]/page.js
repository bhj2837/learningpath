'use client'
import { useState, useEffect } from 'react'
import { useRouter, useParams } from 'next/navigation'
import { api } from '@/lib/api'
import { BackHeader } from '@/app/components/Header'
import { GeneratingScreen, GenerationFailedScreen } from '@/app/components/GenerationStatus'
import { STATUS_OPTIONS, statusInfo } from '@/lib/constants'
import { currentWeekNumber, weekRangeLabel } from '@/lib/dates'
import WeekCard from './WeekCard'
import { useRequireAuth } from '@/lib/useAuth'

export default function RoadmapDetailPage() {
  const router = useRouter()
  const params = useParams()
  const { checked, handleAuthError } = useRequireAuth()
  const [roadmap, setRoadmap] = useState(null)
  const [loading, setLoading] = useState(true)
  const [statusLoading, setStatusLoading] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const [error, setError] = useState('')
  const [editingTitle, setEditingTitle] = useState(false)
  const [titleDraft, setTitleDraft] = useState('')

  useEffect(() => {
    if (!checked) return
    let cancelled = false
    ;(async () => {
      try {
        const data = await api.getRoadmap(params.id)
        if (!cancelled) setRoadmap(data)
      } catch (err) {
        if (handleAuthError(err) || cancelled) return
        // 없거나 남의 로드맵이면 404가 온다. 대시보드로 돌려보낸다.
        router.replace('/dashboard')
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [checked, params.id, router, handleAuthError])

  // 백그라운드 생성이 끝날 때까지 3초마다 상태를 확인한다
  const isGenerating = roadmap?.generation_status === 'pending'
  useEffect(() => {
    if (!isGenerating) return
    const interval = setInterval(async () => {
      try {
        setRoadmap(await api.getRoadmap(params.id))
      } catch (err) {
        handleAuthError(err)
        // 일시적인 네트워크 오류는 다음 주기에 다시 시도한다
      }
    }, 3000)
    return () => clearInterval(interval)
  }, [isGenerating, params.id, handleAuthError])

  const handleRetry = async () => {
    setRetrying(true)
    setError('')
    try {
      setRoadmap(await api.retryGeneration(roadmap.id))
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err.message || '다시 시도하지 못했습니다.')
    } finally {
      setRetrying(false)
    }
  }

  const handleError = (err, fallback = '요청을 처리하지 못했습니다.') => {
    if (handleAuthError(err)) return
    setError(err.message || fallback)
  }

  const handleChecklistToggle = async (weekId, checklistId) => {
    setError('')
    try {
      const updated = await api.toggleChecklist(checklistId)
      setRoadmap((prev) => ({
        ...prev,
        // 모든 항목을 끝내면 서버가 상태를 '완료'로 바꾼다
        status: updated.roadmap_status ?? prev.status,
        weeks: prev.weeks.map((w) =>
          w.id === weekId
            ? {
                ...w,
                checklists: w.checklists.map((c) =>
                  c.id === checklistId ? { ...c, is_completed: updated.is_completed } : c
                ),
              }
            : w
        ),
      }))
    } catch (err) {
      handleError(err, '체크리스트 업데이트에 실패했습니다.')
    }
  }

  /** 주차 카드에서 수정·재생성·항목 변경이 일어났을 때 */
  const handleWeekChange = async (updatedWeek, { refreshRoadmap = false } = {}) => {
    setError('')
    setRoadmap((prev) => ({
      ...prev,
      weeks: prev.weeks.map((w) => (w.id === updatedWeek.id ? updatedWeek : w)),
    }))
    if (refreshRoadmap) {
      // 항목 추가·삭제·재생성은 서버에서 로드맵 상태(완료/진행중)를 바꿀 수 있다
      try {
        const fresh = await api.getRoadmap(roadmap.id)
        setRoadmap((prev) => ({ ...prev, status: fresh.status }))
      } catch (err) {
        handleError(err)
      }
    }
  }

  const updateRoadmapField = async (data, fallback) => {
    setError('')
    try {
      const updated = await api.updateRoadmap(roadmap.id, data)
      setRoadmap((prev) => ({ ...prev, ...data, status: updated.status }))
      return true
    } catch (err) {
      handleError(err, fallback)
      return false
    }
  }

  const saveTitle = async (e) => {
    e.preventDefault()
    const title = titleDraft.trim()
    if (!title) return
    if (await updateRoadmapField({ title }, '제목을 바꾸지 못했습니다.')) setEditingTitle(false)
  }

  const handleStatusChange = async (newStatus) => {
    setStatusLoading(true)
    setError('')
    try {
      const updated = await api.updateRoadmap(roadmap.id, { status: newStatus })
      setRoadmap((prev) => ({ ...prev, status: updated.status }))
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err.message || '상태 변경에 실패했습니다.')
    } finally {
      setStatusLoading(false)
    }
  }

  if (!checked || loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-10 w-10 border-2 border-indigo-600 border-t-transparent mx-auto mb-4" />
          <p className="text-gray-500">로드맵 불러오는 중...</p>
        </div>
      </div>
    )
  }

  if (!roadmap) return null

  if (roadmap.generation_status === 'pending') {
    return <GeneratingScreen roadmap={roadmap} />
  }
  if (roadmap.generation_status === 'failed') {
    return (
      <GenerationFailedScreen
        roadmap={roadmap}
        onRetry={handleRetry}
        retrying={retrying}
        error={error}
      />
    )
  }

  // Stats
  const totalChecks = roadmap.weeks?.reduce((s, w) => s + (w.checklists?.length || 0), 0) || 0
  const doneChecks = roadmap.weeks?.reduce((s, w) => s + (w.checklists?.filter((c) => c.is_completed).length || 0), 0) || 0
  const overallProgress = totalChecks > 0 ? Math.round((doneChecks / totalChecks) * 100) : 0

  const currentStatusInfo = statusInfo(roadmap.status)
  const thisWeek = currentWeekNumber(roadmap.start_date)

  return (
    <div className="min-h-screen bg-gray-50">
      <BackHeader title={roadmap.title} width="max-w-4xl" />

      <main className="max-w-4xl mx-auto px-6 py-10">
        {error && (
          <div
            role="alert"
            className="bg-red-50 border border-red-200 text-red-600 rounded-xl px-4 py-3 text-sm mb-6"
          >
            {error}
          </div>
        )}

        {/* Roadmap Info */}
        <div className="card mb-8">
          <div className="flex items-start justify-between gap-4 mb-4">
            <div className="flex-1">
              <div className="flex flex-wrap gap-2 mb-3">
                <span className="badge bg-indigo-100 text-indigo-700">{roadmap.category}</span>
                <span className="badge bg-purple-100 text-purple-700">{roadmap.current_level}</span>
              </div>
              {editingTitle ? (
                <form onSubmit={saveTitle} className="flex gap-2 mb-2">
                  <input
                    value={titleDraft}
                    onChange={(e) => setTitleDraft(e.target.value)}
                    maxLength={200}
                    aria-label="로드맵 제목"
                    className="input-field flex-1 text-lg font-bold"
                    autoFocus
                  />
                  <button type="submit" className="btn-primary px-4">저장</button>
                  <button type="button" onClick={() => setEditingTitle(false)} className="btn-secondary px-4">
                    취소
                  </button>
                </form>
              ) : (
                <div className="flex items-start gap-2 mb-2 group/title">
                  <h1 className="text-2xl font-bold text-gray-900">{roadmap.title}</h1>
                  <button
                    type="button"
                    onClick={() => {
                      setTitleDraft(roadmap.title)
                      setEditingTitle(true)
                    }}
                    aria-label="제목 수정"
                    className="text-gray-300 hover:text-indigo-600 mt-1"
                  >
                    ✎
                  </button>
                </div>
              )}
              <p className="text-gray-500 text-sm">{roadmap.goal}</p>
              <label className="inline-flex items-center gap-2 mt-3 text-sm text-gray-500">
                <span aria-hidden="true">📅</span> 시작일
                <input
                  type="date"
                  value={roadmap.start_date || ''}
                  onChange={(e) =>
                    updateRoadmapField({ start_date: e.target.value || null }, '시작일을 바꾸지 못했습니다.')
                  }
                  className="border border-gray-200 rounded-lg px-2 py-1 text-gray-700"
                />
              </label>
            </div>

            {/* Status */}
            <div className="flex-shrink-0">
              <select
                aria-label="로드맵 상태"
                value={roadmap.status}
                onChange={(e) => handleStatusChange(e.target.value)}
                disabled={statusLoading}
                className={`text-sm font-medium px-4 py-2 rounded-xl border-0 cursor-pointer ${currentStatusInfo.color} outline-none`}
              >
                {STATUS_OPTIONS.map((s) => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Stats Row */}
          <div className="grid grid-cols-3 gap-4 mb-5 py-4 border-t border-b border-gray-100">
            <div className="text-center">
              <div className="text-2xl font-bold text-indigo-600">{roadmap.duration_weeks}</div>
              <div className="text-xs text-gray-400 mt-0.5">총 주차</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-indigo-600">{Number(roadmap.daily_hours)}</div>
              <div className="text-xs text-gray-400 mt-0.5">하루 시간</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-indigo-600">{overallProgress}%</div>
              <div className="text-xs text-gray-400 mt-0.5">완료율</div>
            </div>
          </div>

          {/* Progress Bar */}
          <div>
            <div className="flex justify-between text-sm text-gray-500 mb-2">
              <span>전체 진도</span>
              <span>{doneChecks} / {totalChecks} 항목 완료</span>
            </div>
            <div
              role="progressbar"
              aria-valuenow={overallProgress}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="전체 진도"
              className="w-full bg-gray-100 rounded-full h-3"
            >
              <div
                className={`h-3 rounded-full transition-all duration-700 ${overallProgress === 100 ? 'bg-green-500' : 'bg-indigo-600'}`}
                style={{ width: `${overallProgress}%` }}
              />
            </div>
          </div>
        </div>

        {/* Weeks */}
        <div className="space-y-4">
          <h2 className="text-lg font-bold text-gray-900">주차별 커리큘럼</h2>
          {roadmap.weeks?.length > 0 ? (
            roadmap.weeks.map((week) => (
              <WeekCard
                key={week.id}
                week={week}
                dateRange={weekRangeLabel(roadmap.start_date, week.week_number)}
                isCurrent={thisWeek === week.week_number}
                onWeekChange={handleWeekChange}
                onToggle={handleChecklistToggle}
                onError={handleError}
              />
            ))
          ) : (
            <div className="card text-center py-10 text-gray-400">
              <p>주차 정보가 없습니다.</p>
            </div>
          )}
        </div>

        {/* Completion Message */}
        {overallProgress === 100 && (
          <div className="mt-6 bg-green-50 border border-green-200 rounded-2xl p-6 text-center">
            <div aria-hidden="true" className="text-4xl mb-3">🎉</div>
            <h3 className="text-lg font-bold text-green-800 mb-1">모든 학습을 완료했어요!</h3>
            <p className="text-green-600 text-sm">축하합니다! 목표를 달성했습니다.</p>
          </div>
        )}
      </main>
    </div>
  )
}
