const ADMIN_TOKEN_SESSION_KEY = 'cid-insights-admin-token'

export function getAdminToken(): string {
  return sessionStorage.getItem(ADMIN_TOKEN_SESSION_KEY) ?? ''
}

export function hasAdminToken(): boolean {
  return getAdminToken().length >= 32
}

export function setAdminToken(token: string): void {
  sessionStorage.setItem(ADMIN_TOKEN_SESSION_KEY, token)
}

export function clearAdminToken(): void {
  sessionStorage.removeItem(ADMIN_TOKEN_SESSION_KEY)
}
