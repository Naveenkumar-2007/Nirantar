/** A merchant role never confers platform-wide access. Called only with the verified server session. */
export function canUsePlatform(
  session: { issuer?: string; sub: string; expiresAt: number } | null,
  env: NodeJS.ProcessEnv = process.env,
): boolean {
  if (!session?.sub || !session.issuer || session.issuer !== env.NIRANTAR_OIDC_ISSUER ||
      !Number.isFinite(session.expiresAt) || session.expiresAt <= Date.now() / 1000 ||
      env.NIRANTAR_DEMO === "1" || !env.NIRANTAR_PLATFORM_KEY?.trim()) return false;
  return (env.NIRANTAR_PLATFORM_SUBJECTS ?? "").split(",").some((sub) => sub.trim() === session.sub);
}
