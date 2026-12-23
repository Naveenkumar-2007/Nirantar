// Public release probe. Never forward cookies, API keys, or upstream response bodies.
export async function GET() {
  const build = process.env.NIRANTAR_BUILD_ID;
  const source = process.env.NIRANTAR_WEB_SOURCE_SHA256;
  const api = process.env.NIRANTAR_API_URL;
  const headers = { "Cache-Control": "no-store" };
  if (api && build && source && /^[a-f0-9]{64}$/.test(source)) {
    try {
      const response = await fetch(`${api}/version`, {
        cache: "no-store", redirect: "error", signal: AbortSignal.timeout(3000),
      });
      const upstream = await response.json();
      if (response.ok && upstream.service === "nirantar-api" && upstream.build === build &&
          typeof upstream.source_sha256 === "string" && /^[a-f0-9]{64}$/.test(upstream.source_sha256)) {
        return Response.json({ build, source, api_source: upstream.source_sha256 }, { headers });
      }
    } catch {
      // Keep server addresses and upstream errors private.
    }
  }
  return Response.json({ ready: false }, { status: 503, headers });
}
