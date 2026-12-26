import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { glob } from 'astro/loaders';

export const collections = {
  camNang: defineCollection({
    loader: glob({ pattern: '*.md', base: './src/content/cam-nang' }),
    schema: z.object({
      tieuDe: z.string().max(65),
      moTa: z.string().max(165),
      ngay: z.coerce.date(),
      capNhat: z.coerce.date().optional(),
      sanPham: z.array(z.string()),
    }),
  }),
};
