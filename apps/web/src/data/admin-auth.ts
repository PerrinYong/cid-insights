const adminTokenKey = 'cid-insights-admin-token'

export function getAdminToken(): string {
  return sessionStorage.getItem(adminTokenKey) ?? ''
}

export function hasAdminToken(): boolean {
  return getAdminToken().length >= 32
}

export function setAdminToken(token: string): void {
  sessionStorage.setItem(adminTokenKey, token)
}

export function clearAdminToken(): void {
  sessionStorage.removeItem(adminTokenKey)
}
