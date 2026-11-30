import { createRemoteJWKSet, jwtVerify } from "jose";
import type { Request, Response, NextFunction } from "express";
import type { UserContext } from "../domain/types.js";

declare global {
  namespace Express {
    interface Request { userContext?: UserContext; }
  }
}

function unauthorized(res: Response) {
  const resource = `${process.env.PUBLIC_BASE_URL ?? "http://127.0.0.1:8791"}/mcp`;
  res.setHeader("WWW-Authenticate", `Bearer resource_metadata="${process.env.PUBLIC_BASE_URL ?? "http://127.0.0.1:8791"}/.well-known/oauth-protected-resource", scope="demand:read demand:write"`);
  return res.status(401).json({ error: "authentication_required", error_description: "Sign in to access your Spot Buying Signals workspace.", resource });
}

export async function authenticate(req: Request, res: Response, next: NextFunction) {
  if (process.env.AUTH_REQUIRED !== "true") {
    req.userContext = { userId: "demo-user", workspaceId: "demo-workspace", role: "owner" };
    return next();
  }
  const token = req.headers.authorization?.match(/^Bearer\s+(.+)$/i)?.[1];
  if (!token || !process.env.JWT_JWKS_URL || !process.env.JWT_ISSUER || !process.env.JWT_AUDIENCE) return unauthorized(res);
  try {
    const result = await jwtVerify(token, createRemoteJWKSet(new URL(process.env.JWT_JWKS_URL)), { issuer: process.env.JWT_ISSUER, audience: process.env.JWT_AUDIENCE });
    const workspaceId = typeof result.payload.workspace_id === "string" ? result.payload.workspace_id : undefined;
    if (!result.payload.sub || !workspaceId) return unauthorized(res);
    req.userContext = { userId: result.payload.sub, workspaceId, role: result.payload.workspace_role === "viewer" ? "viewer" : result.payload.workspace_role === "member" ? "member" : result.payload.workspace_role === "admin" ? "admin" : "owner" };
    next();
  } catch {
    return unauthorized(res);
  }
}

export function protectedResourceMetadata() {
  const base = process.env.PUBLIC_BASE_URL ?? "http://127.0.0.1:8791";
  return {
    resource: `${base}/mcp`,
    authorization_servers: [process.env.AUTHORIZATION_SERVER_URL].filter(Boolean),
    scopes_supported: ["demand:read", "demand:write"],
    bearer_methods_supported: ["header"],
    resource_documentation: `${base}/docs/privacy`,
  };
}
