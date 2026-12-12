'use client'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api } from '@/lib/api'
import { BackHeader } from '@/app/components/Header'
import { GOAL_EXAMPLES } from '@/lib/constants'
import { useRequireAuth } from '@/lib/useAuth'

export default function CreatePage() {
  const router = useRouter()
  const { checked, handleAuthError } = useRequireAuth()
  const [form, setForm] = useState({
    goal: '',
    category: '',
    duration_weeks: 4,
    daily_hours: 2,
    current_level: '',
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  // 선택지·입력 범위는 백엔드(/meta)가 단일 출처다. 프론트에 하드코딩하지 않는다.
  const [meta, setMeta] = useState(null)

  useEffect(() => {
    if (!checked) return
    let cancelled = false
    api
      .getMeta()
      .then((data) => {
        if (cancelled) return
        setMeta(data)
        setForm((prev) => ({
          ...prev,
          category: prev.category || data.categories[0],
          current_level: prev.current_level || data.levels[Math.min(1, data.levels.length - 1)],
        }))
      })
      .catch((err) => {
        if (handleAuthError(err) || cancelled) return
        setError(err.message || '생성 옵션을 불러오지 못했습니다.')
      })
    return () => {
      cancelled = true
    }
  }, [checked, handleAuthError])

  const NUMERIC_FIELDS = ['duration_weeks', 'daily_hours']

  const handleChange = (e) => {
    const { name, value } = e.target
    setForm((prev) => ({
      ...prev,
      [name]: NUMERIC_FIELDS.includes(name) ? Number(value) : value,
    }))
    setError('')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    const goal = form.goal.trim()
    if (!goal) { setError('학습 목표를 입력해주세요.'); return }
    setLoading(true)
    setError('')
    try {
      // 생성은 서버에서 백그라운드로 진행된다. 상세 화면이 완료될 때까지 폴링한다.
      const roadmap = await api.generateRoadmap({ ...form, goal })
      router.push(`/roadmaps/${roadmap.id}`)
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err.message || '로드맵 생성에 실패했습니다. 다시 시도해주세요.')
      setLoading(false)
    }
  }

  if (!checked) return null

  if (!meta) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center px-6">
        {error ? (
          <p role="alert" className="text-red-600 text-sm">{error}</p>
        ) : (
          <div className="animate-spin rounded-full h-10 w-10 border-2 border-indigo-600 border-t-transparent" />
        )}
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <BackHeader title="새 학습 로드맵 생성" />

      <main className="max-w-3xl mx-auto px-6 py-10">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-gray-900 mb-2">어떤 걸 배우고 싶으세요?</h1>
          <p className="text-gray-500">목표를 입력하면 AI가 맞춤 커리큘럼을 30초 만에 만들어드려요.</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Goal */}
          <div className="card">
            <label htmlFor="goal" className="block text-sm font-semibold text-gray-700 mb-3">
              <span aria-hidden="true">🎯</span> 학습 목표{' '}
              <span className="text-red-400" aria-hidden="true">*</span>
            </label>
            <textarea
              id="goal"
              name="goal"
              value={form.goal}
              onChange={handleChange}
              placeholder="예: React를 배워서 웹 개발을 시작하고 싶어요"
              className="input-field resize-none"
              rows={3}
              maxLength={meta.max_goal_length}
              required
            />
            <div className="flex flex-wrap gap-2 mt-3">
              <span className="text-xs text-gray-400 mr-1">예시:</span>
              {GOAL_EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => setForm((prev) => ({ ...prev, goal: ex }))}
                  className="text-xs bg-gray-100 hover:bg-indigo-50 hover:text-indigo-600 text-gray-500 px-3 py-1.5 rounded-lg transition-colors"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>

          {/* Category & Level */}
          <div className="grid grid-cols-2 gap-4">
            <fieldset className="card">
              <legend className="text-sm font-semibold text-gray-700 mb-3">
                <span aria-hidden="true">📂</span> 카테고리
              </legend>
              <div className="flex flex-wrap gap-2">
                {meta.categories.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    aria-pressed={form.category === cat}
                    onClick={() => setForm((prev) => ({ ...prev, category: cat }))}
                    className={`px-4 py-2 rounded-xl text-sm font-medium transition-all ${
                      form.category === cat
                        ? 'bg-indigo-600 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </fieldset>

            <fieldset className="card">
              <legend className="text-sm font-semibold text-gray-700 mb-3">
                <span aria-hidden="true">📊</span> 현재 수준
              </legend>
              <div className="flex flex-wrap gap-2">
                {meta.levels.map((level) => (
                  <button
                    key={level}
                    type="button"
                    aria-pressed={form.current_level === level}
                    onClick={() => setForm((prev) => ({ ...prev, current_level: level }))}
                    className={`px-4 py-2 rounded-xl text-sm font-medium transition-all ${
                      form.current_level === level
                        ? 'bg-indigo-600 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {level}
                  </button>
                ))}
              </div>
            </fieldset>
          </div>

          {/* Duration & Hours */}
          <div className="grid grid-cols-2 gap-4">
            <div className="card">
              <label htmlFor="duration_weeks" className="block text-sm font-semibold text-gray-700 mb-3">
                <span aria-hidden="true">📅</span> 총 학습 기간:{' '}
                <span className="text-indigo-600">{form.duration_weeks}주</span>
              </label>
              <input
                id="duration_weeks"
                type="range"
                name="duration_weeks"
                min={meta.duration_weeks.min}
                max={meta.duration_weeks.max}
                step={meta.duration_weeks.step}
                value={form.duration_weeks}
                onChange={handleChange}
                className="w-full accent-indigo-600"
              />
              <div className="flex justify-between text-xs text-gray-400 mt-1">
                <span>{meta.duration_weeks.min}주</span>
                <span>{meta.duration_weeks.max}주</span>
              </div>
            </div>

            <div className="card">
              <label htmlFor="daily_hours" className="block text-sm font-semibold text-gray-700 mb-3">
                <span aria-hidden="true">⏱</span> 하루 학습 시간:{' '}
                <span className="text-indigo-600">{form.daily_hours}시간</span>
              </label>
              <input
                id="daily_hours"
                type="range"
                name="daily_hours"
                min={meta.daily_hours.min}
                max={meta.daily_hours.max}
                step={meta.daily_hours.step}
                value={form.daily_hours}
                onChange={handleChange}
                className="w-full accent-indigo-600"
              />
              <div className="flex justify-between text-xs text-gray-400 mt-1">
                <span>{meta.daily_hours.min}시간</span>
                <span>{meta.daily_hours.max}시간</span>
              </div>
            </div>
          </div>

          {/* Summary */}
          <div className="bg-indigo-50 border border-indigo-100 rounded-2xl p-5">
            <h3 className="text-sm font-semibold text-indigo-700 mb-3">📋 입력 요약</h3>
            <div className="grid grid-cols-2 gap-y-2 text-sm">
              <span className="text-gray-500">목표</span>
              <span className="text-gray-800 font-medium">{form.goal || '미입력'}</span>
              <span className="text-gray-500">카테고리</span>
              <span className="text-gray-800">{form.category}</span>
              <span className="text-gray-500">기간</span>
              <span className="text-gray-800">{form.duration_weeks}주 ({form.duration_weeks * 7 * form.daily_hours}시간 예상)</span>
              <span className="text-gray-500">하루 학습</span>
              <span className="text-gray-800">{form.daily_hours}시간</span>
              <span className="text-gray-500">수준</span>
              <span className="text-gray-800">{form.current_level}</span>
            </div>
          </div>

          {error && (
            <div role="alert" className="bg-red-50 border border-red-200 text-red-600 rounded-xl px-4 py-3 text-sm">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="btn-primary w-full py-4 text-base disabled:opacity-60"
          >
            {loading ? '생성 요청 중...' : '🤖 AI로 로드맵 생성하기'}
          </button>
        </form>
      </main>
    </div>
  )
}
