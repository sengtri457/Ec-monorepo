import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({ app: "admin", status: "healthy" }, { status: 200 });
}
