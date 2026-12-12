import Link from 'next/link'

export const metadata = { title: '페이지를 찾을 수 없어요 | LearningPath' }

export default function NotFound() {
  return (
    <main className="min-h-screen bg-gray-50 flex items-center justify-center px-6">
      <div className="text-center">
        <div aria-hidden="true" className="text-6xl mb-4">🧭</div>
        <h1 className="text-2xl font-bold text-gray-900 mb-2">페이지를 찾을 수 없어요</h1>
        <p className="text-gray-500 mb-6">주소가 바뀌었거나 삭제된 페이지입니다.</p>
        <Link href="/dashboard" className="btn-primary">
          대시보드로 가기
        </Link>
      </div>
    </main>
  )
}
