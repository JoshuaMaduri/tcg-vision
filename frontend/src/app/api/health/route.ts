import { connection } from "next/server";

/** Liveness probe for the frontend container. Always evaluated at request time. */
export async function GET() {
  await connection();
  return Response.json({ status: "ok", service: "tcg-vision-frontend" });
}
