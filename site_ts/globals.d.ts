// Ambient declarations shared by the site scripts (CommonJS export for the Node tests).
declare const module: { exports: unknown } | undefined;
declare const require: ((path: string) => unknown) | undefined;

/** A forecast distribution as the ledger stores it in `meta.dist`. */
interface Dist {
  kind: string; unit?: string;
  mean?: number; sd?: number; variable?: string;                       // normal
  spot?: number; scale?: number; dof?: number; horizon_days?: number;    // student_t_return
  stat?: string; levels?: number[]; values?: number[];                 // quantiles
  platt?: { coef: number; intercept: number } | null;
}
/** What dist.ts offers to the other scripts. */
interface ArenaDist {
  studentSf(t: number, dof: number): number;
  normalSf(z: number): number;
  probAbove(d: Dist, x: number): number;
  probBelow(d: Dist, x: number): number;
}
