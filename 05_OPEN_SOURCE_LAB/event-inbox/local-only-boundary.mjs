export function isLoopbackRequest(request) {
  try {
    const hostname = new URL(request.url).hostname.replace(/^\[|\]$/g, "");
    return hostname === "127.0.0.1" || hostname === "localhost" || hostname === "::1";
  } catch {
    return false;
  }
}
