'use client'
import { useState } from 'react'
import { api } from '@/lib/api'
import { DEFAULT_RESOURCE_ICON, RESOURCE_ICONS } from '@/lib/constants'

const MAX_INSTRUCTION_LENGTH = 200

function ResourceList({ resources }) {
  if (!resources?.length) return null
  return (
    <div>
      <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">학습 자료</h4>
      <div className="space-y-2">
        {resources.map((res, i) => {
          const icon = (
            <span aria-hidden="true" className="text-xl">
              {RESOURCE_ICONS[res.type] || DEFAULT_RESOURCE_ICON}
            </span>
          )
          // 백엔드가 http(s)가 아닌 url을 빈 문자열로 정규화하므로 링크가 없을 수 있다.
          if (!res.url) {
            return (
              <div key={i} className="flex items-center gap-3 bg-gray-50 rounded-xl px-4 py-3">
                {icon}
                <span className="text-sm text-gray-700 flex-1 min-w-0 truncate">{res.title}</span>
              </div>
            )
          }
          return (
            <a
              key={i}
              href={res.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-3 bg-gray-50 hover:bg-indigo-50 rounded-xl px-4 py-3 transition-colors group"
            >
              {icon}
              <span className="text-sm text-gray-700 group-hover:text-indigo-700 flex-1 min-w-0 truncate">
                {res.title}
              </span>
              <span aria-hidden="true" className="text-gray-300 group-hover:text-indigo-400 text-xs">→</span>
            </a>
          )
        })}
      </div>
    </div>
  )
}

function ChecklistItem({ item, onToggle, onSave, onDelete }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(item.content)
  const [busy, setBusy] = useState(false)

  const save = async (e) => {
    e.preventDefault()
    const content = draft.trim()
    if (!content) return
    setBusy(true)
    const ok = await onSave(item.id, content)
    setBusy(false)
    if (ok) setEditing(false)
  }

  if (editing) {
    return (
      <form onSubmit={save} className="flex items-center gap-2">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          maxLength={500}
          aria-label="체크리스트 항목 내용"
          className="input-field flex-1 py-2 text-sm"
          autoFocus
        />
        <button type="submit" disabled={busy} className="btn-primary px-3 py-2 text-sm">
          저장
        </button>
        <button
          type="button"
          onClick={() => {
            setDraft(item.content)
            setEditing(false)
          }}
          className="text-sm text-gray-500 px-2"
        >
          취소
        </button>
      </form>
    )
  }

  return (
    <div className="flex items-center gap-1 group/item">
      <button
        type="button"
        role="checkbox"
        aria-checked={item.is_completed}
        onClick={() => onToggle(item.id)}
        className={`flex-1 flex items-center gap-3 rounded-xl px-4 py-3 transition-all text-left ${
          item.is_completed ? 'bg-green-50' : 'bg-gray-50 hover:bg-gray-100'
        }`}
      >
        <div
          aria-hidden="true"
          className={`w-5 h-5 rounded-full border-2 flex items-center justify-center flex-shrink-0 transition-all ${
            item.is_completed
              ? 'bg-green-500 border-green-500 text-white'
              : 'border-gray-300 hover:border-indigo-400'
          }`}
        >
          {item.is_completed && <span className="text-xs font-bold">✓</span>}
        </div>
        <span
          className={`text-sm transition-all ${
            item.is_completed ? 'text-gray-400 line-through' : 'text-gray-700'
          }`}
        >
          {item.content}
        </span>
      </button>
      <button
        type="button"
        onClick={() => setEditing(true)}
        aria-label={`"${item.content}" 항목 수정`}
        className="opacity-0 group-hover/item:opacity-100 focus:opacity-100 text-gray-400 hover:text-indigo-600 px-2 py-2 text-sm"
      >
        ✎
      </button>
      <button
        type="button"
        onClick={() => onDelete(item.id)}
        aria-label={`"${item.content}" 항목 삭제`}
        className="opacity-0 group-hover/item:opacity-100 focus:opacity-100 text-gray-400 hover:text-red-500 px-2 py-2"
      >
        ×
      </button>
    </div>
  )
}

function WeekEditForm({ week, onSave, onCancel }) {
  const [form, setForm] = useState({
    title: week.title,
    description: week.description,
    project_suggestion: week.project_suggestion,
  })
  const [busy, setBusy] = useState(false)
  const update = (e) => setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    if (!form.title.trim()) return
    setBusy(true)
    const ok = await onSave(form)
    setBusy(false)
    if (ok) onCancel()
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <label className="block">
        <span className="text-xs font-semibold text-gray-500">주차 제목</span>
        <input name="title" value={form.title} onChange={update} maxLength={200} className="input-field mt-1" />
      </label>
      <label className="block">
        <span className="text-xs font-semibold text-gray-500">학습 내용</span>
        <textarea name="description" value={form.description} onChange={update} rows={3} className="input-field mt-1 resize-none" />
      </label>
      <label className="block">
        <span className="text-xs font-semibold text-gray-500">실습 프로젝트</span>
        <textarea name="project_suggestion" value={form.project_suggestion} onChange={update} rows={2} className="input-field mt-1 resize-none" />
      </label>
      <div className="flex gap-2 justify-end">
        <button type="button" onClick={onCancel} className="btn-secondary">
          취소
        </button>
        <button type="submit" disabled={busy} className="btn-primary disabled:opacity-60">
          {busy ? '저장 중...' : '저장'}
        </button>
      </div>
    </form>
  )
}

function RegeneratePanel({ onRegenerate, onClose }) {
  const [instruction, setInstruction] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    const ok = await onRegenerate(instruction.trim())
    setBusy(false)
    if (ok) onClose()
  }

  return (
    <form onSubmit={submit} className="bg-indigo-50 border border-indigo-100 rounded-xl p-4 space-y-3">
      <p className="text-sm text-indigo-800">
        이 주차를 AI가 새로 씁니다. 체크리스트 완료 기록은 초기화돼요.
      </p>
      <input
        value={instruction}
        onChange={(e) => setInstruction(e.target.value)}
        maxLength={MAX_INSTRUCTION_LENGTH}
        placeholder="원하는 방향 (선택) 예: 이론보다 실습 위주로"
        aria-label="다시 만들 때 요청 사항"
        className="input-field text-sm"
        disabled={busy}
      />
      <div className="flex gap-2 justify-end">
        <button type="button" onClick={onClose} disabled={busy} className="btn-secondary">
          취소
        </button>
        <button type="submit" disabled={busy} className="btn-primary disabled:opacity-60">
          {busy ? 'AI가 다시 쓰는 중...' : '다시 만들기'}
        </button>
      </div>
    </form>
  )
}

export default function WeekCard({ week, dateRange, isCurrent, onWeekChange, onToggle, onError }) {
  const [open, setOpen] = useState(isCurrent || week.week_number === 1)
  const [mode, setMode] = useState('view') // view | edit | regenerate
  const [newItem, setNewItem] = useState('')

  const total = week.checklists?.length || 0
  const done = week.checklists?.filter((c) => c.is_completed).length || 0
  const progress = total > 0 ? Math.round((done / total) * 100) : 0
  const allDone = done === total && total > 0

  /** API 호출을 감싸 실패 시 상위에 알리고, 성공 여부를 돌려준다 */
  const run = async (fn) => {
    try {
      await fn()
      return true
    } catch (err) {
      onError(err)
      return false
    }
  }

  const saveWeek = (data) =>
    run(async () => {
      const updated = await api.updateWeek(week.id, data)
      onWeekChange({ ...week, ...updated, checklists: week.checklists })
    })

  const regenerate = (instruction) =>
    run(async () => {
      onWeekChange(await api.regenerateWeek(week.id, instruction), { refreshRoadmap: true })
    })

  const saveItem = (id, content) =>
    run(async () => {
      const updated = await api.updateChecklist(id, content)
      onWeekChange({
        ...week,
        checklists: week.checklists.map((c) => (c.id === id ? { ...c, content: updated.content } : c)),
      })
    })

  const deleteItem = (id) =>
    run(async () => {
      await api.deleteChecklist(id)
      onWeekChange(
        { ...week, checklists: week.checklists.filter((c) => c.id !== id) },
        { refreshRoadmap: true }
      )
    })

  const addItem = async (e) => {
    e.preventDefault()
    const content = newItem.trim()
    if (!content) return
    const ok = await run(async () => {
      const created = await api.createChecklist(week.id, content)
      onWeekChange({ ...week, checklists: [...week.checklists, created] }, { refreshRoadmap: true })
    })
    if (ok) setNewItem('')
  }

  return (
    <div className={`card overflow-hidden ${isCurrent ? 'ring-2 ring-indigo-400' : ''}`}>
      {/* Week Header */}
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="w-full flex items-center gap-4 text-left"
      >
        <div
          aria-hidden="true"
          className={`w-10 h-10 rounded-xl flex items-center justify-center text-white font-bold flex-shrink-0 ${
            allDone ? 'bg-green-500' : 'bg-indigo-600'
          }`}
        >
          {allDone ? '✓' : week.week_number}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <h3 className="font-semibold text-gray-900 truncate">
              {week.week_number}주차. {week.title}
            </h3>
            {isCurrent && <span className="badge bg-indigo-600 text-white flex-shrink-0">이번 주</span>}
            {total > 0 && (
              <span className="badge bg-indigo-50 text-indigo-600 flex-shrink-0">
                {done}/{total}
              </span>
            )}
          </div>
          {dateRange && <p className="text-xs text-gray-400 mb-1">{dateRange}</p>}
          {total > 0 && (
            <div
              role="progressbar"
              aria-valuenow={progress}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={`${week.week_number}주차 진도`}
              className="w-full bg-gray-100 rounded-full h-1.5"
            >
              <div
                className={`h-1.5 rounded-full transition-all duration-500 ${allDone ? 'bg-green-500' : 'bg-indigo-500'}`}
                style={{ width: `${progress}%` }}
              />
            </div>
          )}
        </div>
        <div className="flex items-center gap-3 flex-shrink-0">
          <span className="text-xs text-gray-400">
            <span aria-hidden="true">⏱</span> {week.estimated_hours}h
          </span>
          <span
            aria-hidden="true"
            className={`text-gray-400 transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
          >
            ▼
          </span>
        </div>
      </button>

      {open && (
        <div className="mt-5 pt-5 border-t border-gray-100 space-y-5">
          {mode === 'view' && (
            <div className="flex gap-2 justify-end">
              <button type="button" onClick={() => setMode('edit')} className="text-xs text-gray-500 hover:text-indigo-600">
                ✎ 내용 수정
              </button>
              <button type="button" onClick={() => setMode('regenerate')} className="text-xs text-gray-500 hover:text-indigo-600">
                🤖 AI로 다시 만들기
              </button>
            </div>
          )}
          {mode === 'regenerate' && (
            <RegeneratePanel onRegenerate={regenerate} onClose={() => setMode('view')} />
          )}

          {mode === 'edit' ? (
            <WeekEditForm week={week} onSave={saveWeek} onCancel={() => setMode('view')} />
          ) : (
            <>
              <p className="text-sm text-gray-600 leading-relaxed">{week.description}</p>
              <ResourceList resources={week.resources} />
              {week.project_suggestion && (
                <div className="bg-purple-50 border border-purple-100 rounded-xl px-4 py-3">
                  <div className="flex items-center gap-2 mb-1">
                    <span aria-hidden="true" className="text-purple-600">💡</span>
                    <span className="text-xs font-semibold text-purple-700 uppercase tracking-wide">실습 프로젝트</span>
                  </div>
                  <p className="text-sm text-purple-800">{week.project_suggestion}</p>
                </div>
              )}
            </>
          )}

          {/* Checklists */}
          <div>
            <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">체크리스트</h4>
            <div className="space-y-2">
              {week.checklists?.map((item) => (
                <ChecklistItem
                  key={item.id}
                  item={item}
                  onToggle={(id) => onToggle(week.id, id)}
                  onSave={saveItem}
                  onDelete={deleteItem}
                />
              ))}
            </div>
            <form onSubmit={addItem} className="flex gap-2 mt-3">
              <input
                value={newItem}
                onChange={(e) => setNewItem(e.target.value)}
                maxLength={500}
                placeholder="항목 추가"
                aria-label={`${week.week_number}주차 체크리스트 항목 추가`}
                className="input-field flex-1 py-2 text-sm"
              />
              <button type="submit" className="btn-secondary px-4 py-2 text-sm">
                추가
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
