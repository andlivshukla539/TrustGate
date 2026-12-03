/**
 * The web app consumes the shared contract directly.
 *
 * The types live in `packages/shared-types` (mirroring `apps/api/models.py`);
 * this module only re-exports them so existing `@/lib/types` imports keep
 * working and there is exactly one definition to maintain.
 */
export * from '../../../packages/shared-types';
