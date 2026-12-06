import type { Medicine } from "@/types/medicine";

// No data imports here: client components import this file, and anything it
// imports ends up in the browser bundle.

export function snippet(text?: string | null, max = 110): string {
  if (!text) return "";
  const clean = text
    .replace(/<br\s*\/?>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (clean.length <= max) return clean;
  return `${clean.slice(0, max).trimEnd()}…`;
}

/** Scraped descriptions may contain HTML (<p>, <br>, <li>, tables) — split into plain paragraphs. */
export function descriptionParagraphs(text?: string | null): string[] {
  if (!text) return [];
  return text
    .replace(/<br\s*\/?>|<\/(p|li|tr|ul|table)>/gi, "\n")
    .replace(/<\/td>/gi, " ")
    .replace(/<[^>]+>/g, "")
    .split(/\n+/)
    .map((p) => p.replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

export function presentFields(
  medicine: Medicine
): { label: string; value: string }[] {
  const rows: { label: string; value: string }[] = [];
  const push = (label: string, value?: string | null) => {
    if (value && String(value).trim()) {
      rows.push({ label, value: String(value).trim() });
    }
  };

  push("Category", medicine.parentCategory);
  push("Dosage form", medicine.category || medicine.dosageForm);
  push("Composition", medicine.composition);
  push("Strength", medicine.strength);
  push("Brand", medicine.brand);
  push("Packaging", medicine.packaging);
  push("MOQ", medicine.moq);
  push("Price", medicine.price);

  if (medicine.specs) {
    for (const [label, value] of Object.entries(medicine.specs)) {
      if (!value?.trim()) continue;
      if (rows.some((r) => r.label.toLowerCase() === label.toLowerCase())) {
        continue;
      }
      push(label, value);
    }
  }

  if (medicine.certifications?.length) {
    push("Certifications", medicine.certifications.join(", "));
  }

  return rows;
}
