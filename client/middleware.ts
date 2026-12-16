import { NextRequest, NextResponse } from "next/server";

function apiOrigin(): string | null {
  const configured = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  try {
    const url = new URL(configured);
    return url.protocol === "http:" || url.protocol === "https:" ? url.origin : null;
  } catch {
    return null;
  }
}

export function middleware(request: NextRequest) {
  const nonceBytes = new Uint8Array(16);
  crypto.getRandomValues(nonceBytes);
  let binary = "";
  for (let i = 0; i < nonceBytes.length; i += 1) binary += String.fromCharCode(nonceBytes[i]);
  const nonce = btoa(binary);
  const isProduction = process.env.NODE_ENV === "production";
  const api = apiOrigin();

  const scriptSources = [`'self'`, `'nonce-${nonce}'`, "'strict-dynamic'"];
  if (!isProduction) scriptSources.push("'unsafe-eval'");
  const connectSources = ["'self'", api].filter(Boolean);
  if (!isProduction) connectSources.push("ws:", "wss:");

  const csp = [
    "default-src 'self'",
    `script-src ${scriptSources.join(" ")}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src ${connectSources.join(" ")}`,
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    ...(isProduction ? ["upgrade-insecure-requests"] : []),
  ].join("; ");

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  matcher: [
    {
      source: "/((?!_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
