import { revalidatePath, revalidateTag } from "next/cache";
import { NextResponse } from "next/server";
import {
  addReview,
  getAllReviews,
  REVIEWS_TAG,
} from "@/lib/reviews-store";
import { computeReviewStats, titleForRating } from "@/lib/reviews";
import { getMedicineBySlug } from "@/lib/medicines";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Strip control characters and cap length. No HTML-entity encoding here:
 * React escapes text on render, so encoding would show "&#x27;" to readers.
 */
function sanitizeText(text: string, max = 200): string {
  // eslint-disable-next-line no-control-regex
  return text.replace(/[\u0000-\u0008\u000B-\u001F\u007F]/g, "").slice(0, max);
}

/**
 * Best-effort throttle: at most RATE_LIMIT reviews per address per window.
 * It lives in this server instance's memory, so it slows casual spam rather
 * than guaranteeing a hard limit across all of Vercel's instances.
 */
const RATE_LIMIT = 3;
const RATE_WINDOW_MS = 10 * 60 * 1000;
const recentPosts = new Map<string, number[]>();

function rateLimited(ip: string): boolean {
  const now = Date.now();
  const times = (recentPosts.get(ip) || []).filter(
    (t) => now - t < RATE_WINDOW_MS
  );
  if (times.length >= RATE_LIMIT) {
    recentPosts.set(ip, times);
    return true;
  }
  times.push(now);
  recentPosts.set(ip, times);
  if (recentPosts.size > 5000) {
    // Drop the oldest entries so the map can't grow without bound.
    for (const key of Array.from(recentPosts.keys()).slice(0, 1000)) {
      recentPosts.delete(key);
    }
  }
  return false;
}

function clientIp(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for");
  return (
    forwarded?.split(",")[0]?.trim() ||
    request.headers.get("x-real-ip") ||
    "unknown"
  );
}

export async function GET() {
  const reviews = await getAllReviews();
  const stats = computeReviewStats(reviews);
  return NextResponse.json({ reviews, stats });
}

export async function POST(request: Request) {
  let body: Record<string, unknown>;
  try {
    const parsed = await request.json();
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error("not an object");
    }
    body = parsed as Record<string, unknown>;
  } catch {
    return NextResponse.json(
      { error: "Invalid request." },
      { status: 400 }
    );
  }

  // Hidden form field that people never see or fill in; bots usually do.
  // Pretend it worked so they don't retry, but save nothing.
  if (String(body.website || "").trim()) {
    return NextResponse.json({ ok: true });
  }

  try {
    const rating = Number(body.rating);
    const rawText = String(body.body || "").trim();
    const text = sanitizeText(rawText, 1200);
    const name = sanitizeText(String(body.name || "").trim());
    const location = sanitizeText(String(body.location || "").trim());
    // Reviews must be tagged with a real catalog product; take its name from
    // the catalog rather than trusting the name the browser sent.
    const medicine = getMedicineBySlug(String(body.medicineSlug || "").trim());
    const medicineName = medicine?.name || "";
    const medicineSlug = medicine?.slug || "";

    if (!name) {
      return NextResponse.json(
        { error: "Please enter your name." },
        { status: 400 }
      );
    }
    if (!medicine) {
      return NextResponse.json(
        { error: "Please select a medicine." },
        { status: 400 }
      );
    }
    if (!Number.isFinite(rating) || rating < 1 || rating > 5) {
      return NextResponse.json(
        { error: "Rating must be between 1 and 5." },
        { status: 400 }
      );
    }
    if (text.length < 10) {
      return NextResponse.json(
        { error: "Please write a review of at least 10 characters." },
        { status: 400 }
      );
    }
    if (rawText.length > 1200) {
      return NextResponse.json(
        { error: "Review is too long (max 1200 characters)." },
        { status: 400 }
      );
    }

    if (rateLimited(clientIp(request))) {
      return NextResponse.json(
        {
          error:
            "You've posted several reviews in a short time. Please try again later.",
        },
        { status: 429 }
      );
    }

    const { review, reviews } = await addReview({
      name,
      location,
      rating: Math.round(rating),
      title: titleForRating(Math.round(rating)),
      body: text,
      medicineName: medicineName || null,
      medicineSlug: medicineSlug || null,
      verified: false,
    });

    revalidateTag(REVIEWS_TAG);
    revalidatePath("/reviews");
    revalidatePath("/");
    revalidatePath("/about");

    return NextResponse.json({
      ok: true,
      review,
      stats: computeReviewStats(reviews),
    });
  } catch (err) {
    console.error("POST /api/reviews", err);
    return NextResponse.json(
      {
        error: "Could not save your review right now. Please try again shortly.",
      },
      { status: 500 }
    );
  }
}
