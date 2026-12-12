export async function registerNewUser(page) {
  const username = `e2e${Date.now()}${Math.floor(Math.random() * 1000)}`
  await page.goto('/auth?tab=register')
  await page.fill('input[name=username]', username)
  await page.fill('input[name=email]', `${username}@example.com`)
  await page.fill('input[name=password]', 'Very-Secure-Pass-123')
  await page.click('button[type=submit]')
  await page.waitForURL('**/dashboard')
  return username
}

export async function createRoadmap(page, goal) {
  await page.goto('/create')
  await page.fill('#goal', goal)
  await page.click('button[type=submit]')
  await page.waitForURL(/\/roadmaps\/\d+$/)
}
