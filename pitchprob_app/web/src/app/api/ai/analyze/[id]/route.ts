import { NextResponse } from "next/server";
import { analyzeMatch } from "@/lib/api";

/** Proxy the FastAPI on-demand AI analysis endpoint (design section 10.2). */
export async function POST(_request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  if (!/^\d+$/.test(id) || Number(id) <= 0) {
    return NextResponse.json({ detail: "Match not found" }, { status: 404 });
  }
  try {
    await analyzeMatch(Number(id));
    return NextResponse.json({ status: "completed" });
  } catch (error) {
    if (error instanceof Error) {
      if (error.message === "404") {
        return NextResponse.json({ detail: "Match not found" }, { status: 404 });
      }
      return NextResponse.json({ detail: error.message }, { status: 502 });
    }
    return NextResponse.json({ detail: "The AI analysis service could not be reached." }, { status: 502 });
  }
}
