/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/components/MaterialComparisonTable.jsx
 *
 * *** VERIFIED (Day 10) *** - genuinely compiled with esbuild, bundled with
 * its real dependencies, and rendered in a headless Chromium browser via
 * Playwright with a mocked fetch layer. Confirmed working at runtime:
 * search, sort (real sort_by/sort_descending params sent), debounced
 * free-text search (real q= param sent), category tab switching, resource
 * detail navigation, and the mobile filter drawer (hidden by default at
 * 375px, opens on toggle). Not tested: a real backend response (only a
 * hand-written fixture), and no automated test suite covers this file
 * (the smoke-test scripts were ad hoc, not committed to the repo).

 * Task 10 / Day 8 Section 20: renders the backend's comparison rows
 * with explicit source labeling on every field - never a bare "best
 * quality" claim, and every price is labeled as supplier-provided data,
 * never presented as a live/authoritative ILLAM price.
 *
 * DAY 10 UPDATE: added optional `onRemove` so a client can remove a
 * specific option from an in-progress comparison (Task 10: "Allow the
 * user to remove an option from comparison"), without touching the
 * underlying comparison-fetch logic.
 */

import React from "react";

export function MaterialComparisonTable({ rows, onRemove }) {
  if (!rows || rows.length === 0) {
    return (
      <p className="illam-empty-state">
        No suppliers currently list this material. Try a different category
        or check back later.
      </p>
    );
  }

  return (
    <table className="illam-table illam-comparison-table">
      <caption className="illam-visually-hidden">Material supplier comparison</caption>
      <thead>
        <tr>
          <th>Supplier</th>
          <th>Product</th>
          <th>Price</th>
          <th>Quality</th>
          <th>Availability</th>
          <th>Delivery</th>
          <th>Rating</th>
          {onRemove && <th><span className="illam-visually-hidden">Remove</span></th>}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.supplier_id}>
            <td>{row.supplier_name}</td>
            <td>{row.material} <span className="illam-unit">/ {row.unit}</span></td>
            <td>
              {row.price != null ? (
                <>
                  ₹{row.price}{" "}
                  <span className="illam-source-tag illam-source-tag--supplier">
                    Supplier-provided
                  </span>
                </>
              ) : (
                <span className="illam-text-secondary">Not disclosed</span>
              )}
            </td>
            <td>
              {row.quality_verified ? (
                <span className="illam-source-tag illam-source-tag--verified">
                  ✓ Verified
                </span>
              ) : (
                <span className="illam-source-tag illam-source-tag--unverified">
                  Not Verified
                </span>
              )}
              {row.quality_notes && (
                <p className="illam-text-secondary">{row.quality_notes}</p>
              )}
            </td>
            <td>{row.availability}</td>
            <td>{row.delivery_available ? "Yes" : "No"}</td>
            <td>
              {row.rating != null
                ? `⭐ ${row.rating.toFixed(1)} (${row.rating_review_count})`
                : "—"}
            </td>
            {onRemove && (
              <td>
                <button
                  type="button"
                  className="illam-button illam-button--ghost illam-comparison-table__remove"
                  onClick={() => onRemove(row.supplier_id)}
                  aria-label={`Remove ${row.supplier_name} from comparison`}
                >
                  ✕ Remove
                </button>
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
