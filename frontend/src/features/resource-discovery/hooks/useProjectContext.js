/**
 * ILLAM Frontend - Resource Discovery
 * features/resource-discovery/hooks/useProjectContext.js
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

 * Day 10 Task 8/12: "If the client has an existing ILLAM project,
 * allow resource discovery to use the project context... Do NOT
 * implement AI recommendations yet. Create the clean data flow
 * required for future integration."
 *
 * This hook does exactly that and nothing more: it exposes whatever
 * project context is available (location, budget, required stage/
 * skill/material) as a plain object, and a `applyToFilters` helper
 * that pre-fills a filter object with it. There is no ranking, no
 * scoring, no "AI recommends this engineer" logic here - that is
 * explicitly deferred (Day 8 Section 41 / this brief's instruction).
 */

import { useMemo } from "react";

/**
 * @param {object|null} project - the active ILLAM project, in whatever
 *   shape the Project Workspace module (Day 4/7) already provides. Only
 *   the fields below are read; everything else is ignored here.
 * @returns {{
 *   hasProject: boolean,
 *   location: {lat:number,lng:number,city?:string}|null,
 *   budget: {min?:number,max?:number}|null,
 *   requiredStage: string|null,
 *   requiredSkill: string|null,
 *   requiredMaterialCategory: string|null,
 *   applyToFilters: (baseFilters: object, resourceType: string) => object,
 * }}
 */
export function useProjectContext(project) {
  return useMemo(() => {
    if (!project) {
      return {
        hasProject: false,
        location: null,
        budget: null,
        requiredStage: null,
        requiredSkill: null,
        requiredMaterialCategory: null,
        applyToFilters: (baseFilters) => baseFilters,
      };
    }

    const location = project.land?.location
      ? {
          lat: project.land.location.latitude,
          lng: project.land.location.longitude,
          city: project.land.location.city,
        }
      : null;

    const budget = project.budget
      ? { min: project.budget.min, max: project.budget.max }
      : null;

    const requiredStage = project.currentStage || project.current_stage || null;
    const requiredSkill = project.requiredSkill || project.required_skill || null;
    const requiredMaterialCategory =
      project.requiredMaterialCategory || project.required_material_category || null;

    /**
     * Pre-fills (does NOT overwrite anything the user already typed)
     * filter fields from project context, per resource type. This is a
     * plain, deterministic mapping - not a recommendation engine.
     */
    function applyToFilters(baseFilters, resourceType) {
      const next = { ...baseFilters };

      if (location && next.lat == null && next.lng == null) {
        next.lat = location.lat;
        next.lng = location.lng;
      }

      if (budget?.max != null && next.max_budget == null && next.max_price == null) {
        if (resourceType === "supplier") next.max_price = budget.max;
        else next.max_budget = budget.max;
      }

      if (resourceType === "labour_team" && requiredSkill && next.skill == null) {
        next.skill = requiredSkill;
      }

      if (resourceType === "supplier" && requiredMaterialCategory && next.material_category == null) {
        next.material_category = requiredMaterialCategory;
      }

      return next;
    }

    return {
      hasProject: true,
      location,
      budget,
      requiredStage,
      requiredSkill,
      requiredMaterialCategory,
      applyToFilters,
    };
  }, [project]);
}
