import { describe, expect, it } from "vitest";

import {
  canOpenDemoModule,
  FUNCTIONAL_MODULES,
  moduleRouteIsAuthorized,
  MODULE_BY_CODE,
} from "./moduleRegistry";

describe("functional module registry", () => {
  it("registers all 44 modules once with unique module codes", () => {
    const codes = FUNCTIONAL_MODULES.map((module) => module.code);
    expect(FUNCTIONAL_MODULES).toHaveLength(44);
    expect(new Set(codes).size).toBe(44);
    expect(MODULE_BY_CODE.size).toBe(44);
  });

  it("requires the module owner workspace grant for deep links", () => {
    expect(moduleRouteIsAuthorized("BED", "ipd", ["ipd"])).toBe(true);
    expect(moduleRouteIsAuthorized("BED", "facilities", ["facilities"])).toBe(
      false,
    );
    expect(moduleRouteIsAuthorized("BED", "ipd", [])).toBe(false);
    expect(moduleRouteIsAuthorized("UNKNOWN", "ipd", ["ipd"])).toBe(false);
  });

  it("applies role mappings only to demo workspaces", () => {
    expect(canOpenDemoModule("ER", "R-03")).toBe(true);
    expect(canOpenDemoModule("ER", "R-01")).toBe(false);
    expect(canOpenDemoModule("APT", "R-01")).toBe(true);
  });
});
