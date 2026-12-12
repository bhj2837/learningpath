'use client'
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { BackHeader } from '@/app/components/Header'
import { useRequireAuth } from '@/lib/useAuth'

function Stat({ label, value }) {
  return (
    <div className="text-center">
      <div className="text-2xl font-bold text-indigo-600">{value}</div>
      <div className="text-xs text-gray-400 mt-0.5">{label}</div>
    </div>
  )
}

function PasswordForm({ onAuthError }) {
  const [form, setForm] = useState({ current: '', next: '', confirm: '' })
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState({ type: '', text: '' })
  const update = (e) => setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    if (form.next !== form.confirm) {
      setMessage({ type: 'error', text: '새 비밀번호가 서로 다릅니다.' })
      return
    }
    setBusy(true)
    setMessage({ type: '', text: '' })
    try {
      const data = await api.changePassword(form.current, form.next)
      // 서버가 기존 토큰을 폐기하고 새 토큰을 준다
      localStorage.setItem('authToken', data.token)
      setForm({ current: '', next: '', confirm: '' })
      setMessage({ type: 'ok', text: '비밀번호를 변경했습니다.' })
    } catch (err) {
      // 현재 비밀번호 오류는 400이므로 세션 만료(401)와 구분된다
      if (onAuthError(err)) return
      setMessage({ type: 'error', text: err.message || '비밀번호를 변경하지 못했습니다.' })
    } finally {
      setBusy(false)
    }
  }

  const field = (name, label, autoComplete) => (
    <label className="block">
      <span className="text-sm font-medium text-gray-700">{label}</span>
      <input
        type="password"
        name={name}
        value={form[name]}
        onChange={update}
        autoComplete={autoComplete}
        required
        className="input-field mt-1"
      />
    </label>
  )

  return (
    <form onSubmit={submit} className="card space-y-4">
      <h2 className="text-lg font-bold text-gray-900">비밀번호 변경</h2>
      {field('current', '현재 비밀번호', 'current-password')}
      {field('next', '새 비밀번호', 'new-password')}
      {field('confirm', '새 비밀번호 확인', 'new-password')}
      {message.text && (
        <p
          role={message.type === 'error' ? 'alert' : 'status'}
          className={`text-sm ${message.type === 'error' ? 'text-red-600' : 'text-green-600'}`}
        >
          {message.text}
        </p>
      )}
      <button type="submit" disabled={busy} className="btn-primary w-full disabled:opacity-60">
        {busy ? '변경 중...' : '비밀번호 변경'}
      </button>
    </form>
  )
}

export default function ProfilePage() {
  const { checked, handleAuthError } = useRequireAuth()
  const [profile, setProfile] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!checked) return
    let cancelled = false
    api
      .getProfile()
      .then((data) => !cancelled && setProfile(data))
      .catch((err) => {
        if (handleAuthError(err) || cancelled) return
        setError(err.message || '프로필을 불러오지 못했습니다.')
      })
    return () => {
      cancelled = true
    }
  }, [checked, handleAuthError])

  if (!checked) return null

  const progress =
    profile && profile.total_checklist_count > 0
      ? Math.round((profile.completed_checklist_count / profile.total_checklist_count) * 100)
      : 0

  return (
    <div className="min-h-screen bg-gray-50">
      <BackHeader title="내 프로필" />
      <main className="max-w-3xl mx-auto px-6 py-10 space-y-6">
        {error && (
          <div role="alert" className="bg-red-50 border border-red-200 text-red-600 rounded-xl px-4 py-3 text-sm">
            {error}
          </div>
        )}
        {profile && (
          <div className="card">
            <h1 className="text-2xl font-bold text-gray-900">{profile.username}</h1>
            <p className="text-sm text-gray-500 mt-1">
              {profile.email || '이메일 미등록'} · {new Date(profile.date_joined).toLocaleDateString('ko-KR')} 가입
            </p>
            <div className="grid grid-cols-3 gap-4 mt-6 pt-5 border-t border-gray-100">
              <Stat label="로드맵" value={profile.roadmap_count} />
              <Stat label="완료한 로드맵" value={profile.completed_roadmap_count} />
              <Stat label="체크리스트 달성률" value={`${progress}%`} />
            </div>
          </div>
        )}
        <PasswordForm onAuthError={handleAuthError} />
      </main>
    </div>
  )
}
