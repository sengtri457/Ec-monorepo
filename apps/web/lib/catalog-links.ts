export type MegaMenuKey = "men" | "women" | "footwear" | null;

export interface CatalogFilterParams {
  audience?: string;
  dept?: string;
  subcategory?: string;
  search?: string;
  sort?: string;
}

/**
 * Builds canonical `/catalog` query URLs shared by primary nav links and overlays.
 */
export function buildCatalogHref(params: CatalogFilterParams): string {
  const searchParams = new URLSearchParams();
  if (params.audience) searchParams.set("audience", params.audience);
  if (params.dept) searchParams.set("dept", params.dept);
  if (params.subcategory) searchParams.set("subcategory", params.subcategory);
  if (params.search) searchParams.set("q", params.search);
  if (params.sort) searchParams.set("sort", params.sort);
  const queryString = searchParams.toString();
  return queryString ? `/catalog?${queryString}` : "/catalog";
}
