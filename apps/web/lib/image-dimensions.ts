export interface ImageDimensions {
  width: number;
  height: number;
}

export const DEFAULT_PRODUCT_IMAGE_DIMENSIONS: ImageDimensions = {
  width: 682,
  height: 961,
};

export const LOCAL_PRODUCT_IMAGE_DIMENSIONS: Readonly<
  Record<string, ImageDimensions>
> = {
  "/collection/ctrl-blazer.webp": { width: 530, height: 866 },
  "/collection/ctrl-hoodie.webp": { width: 732, height: 1024 },
  "/collection/ctrl-jeans.webp": { width: 520, height: 1072 },
  "/collection/ctrl-sweater.webp": { width: 682, height: 961 },
  "/collection/es.jpg": { width: 1200, height: 2133 },
  "/collection/rack-black-denim.webp": { width: 443, height: 1103 },
  "/collection/rack-cable-knit.webp": { width: 760, height: 1059 },
  "/collection/rack-carpenter-denim.webp": { width: 479, height: 1104 },
  "/collection/rack-charcoal-trouser.webp": { width: 392, height: 1096 },
  "/collection/rack-corduroy-shirt.webp": { width: 764, height: 1018 },
  "/collection/rack-field-jacket.webp": { width: 756, height: 1019 },
  "/collection/rack-green-quarter-zip.webp": { width: 741, height: 1088 },
  "/collection/rack-grey-hoodie.webp": { width: 722, height: 1003 },
  "/collection/rack-khaki-chino.webp": { width: 427, height: 1113 },
  "/collection/rack-leather-bomber.webp": { width: 783, height: 1094 },
  "/collection/rack-mohair-cardigan.webp": { width: 759, height: 1111 },
  "/collection/rack-wool-overcoat.webp": { width: 528, height: 1064 },
  "/products/shoe-nitro-runner.webp": { width: 1024, height: 1024 },
};

/**
 * Returns natural pixel dimensions for a product image so SSR renders exact aspect boxes.
 */
export function getProductImageDimensions(
  src?: string | null,
  explicitWidth?: number,
  explicitHeight?: number,
): ImageDimensions {
  if (
    explicitWidth &&
    explicitHeight &&
    explicitWidth > 0 &&
    explicitHeight > 0
  ) {
    return { width: explicitWidth, height: explicitHeight };
  }

  if (src) {
    const normalized = src.split("?")[0];
    const known = LOCAL_PRODUCT_IMAGE_DIMENSIONS[normalized];
    if (known) {
      return known;
    }
  }

  return DEFAULT_PRODUCT_IMAGE_DIMENSIONS;
}

/**
 * Computes a clamped aspect ratio for hanging rack frames so slim trousers and wide knits align evenly.
 */
export function getRackFrameAspectRatio(dims: ImageDimensions): number {
  const ratio = dims.width > 0 && dims.height > 0 ? dims.width / dims.height : 0.7;
  return Number(Math.min(0.85, Math.max(0.46, ratio)).toFixed(4));
}
