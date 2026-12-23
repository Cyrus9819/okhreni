import type { Category, Product } from './types'

export const groups = [
  'Pull-up equipment', 'Parallettes', 'Dip equipment',
  'Resistance training', 'Gymnastics equipment', 'Accessories'
] as const

export const slug = (name: string) => name.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-')

export type Sort = '' | 'low' | 'high'

export function selectProducts(products: Product[], categories: Category[], group: string, query: string, sort: Sort = '') {
  const category = categories.find(c => c.slug === group)
  const term = query.trim().toLowerCase()
  const matches = products.filter(p => p.is_active && (!group || p.category_id === category?.id)
    && (p.name + ' ' + p.description).toLowerCase().includes(term))
  if (sort) matches.sort((a,b) => (a.price_npr-b.price_npr)*(sort==='low'?1:-1))
  return matches
}

function record(value: unknown): value is Record<string,unknown> {
  return typeof value === 'object' && value !== null
}

function positive(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value > 0
}

function named(value: unknown) {
  return record(value) && positive(value.id) && typeof value.name === 'string' &&
    !!value.name.trim() && typeof value.slug === 'string' && !!value.slug.trim()
}

function visibleProductName(name: string) {
  // Preserve joiners used within Nepali words, but require visible content.
  return !name.includes('\uFEFF') && /[\p{L}\p{N}\p{P}\p{S}]/u.test(
    name.replace(/[\u115F\u1160\u2800\u3164\uFFA0]/gu, '')
  )
}

export function product(value: unknown): Product {
  if (!record(value) || !named(value) || typeof value.name !== 'string' || !visibleProductName(value.name) || typeof value.description !== 'string' ||
      !positive(value.price_npr) || !(value.stock === 0 || positive(value.stock)) ||
      !(value.category_id === null || positive(value.category_id)) ||
      !(value.image_url === null || typeof value.image_url === 'string') ||
      typeof value.is_active !== 'boolean') throw Error('Invalid product')
  return value as Product
}

export function products(value: unknown): Product[] {
  if (!Array.isArray(value)) throw Error('Invalid catalogue')
  const items = value.map(product)
  if (new Set(items.map(p=>p.id)).size !== items.length) throw Error('Duplicate product')
  return items
}

export function categories(value: unknown): Category[] {
  if (!Array.isArray(value) || !value.every(named) ||
      new Set(value.map(c=>c.id)).size !== value.length ||
      new Set(value.map(c=>c.slug)).size !== value.length) throw Error('Invalid categories')
  return value
}

export function imageUrl(path: string | null, origin: string) {
  if (!path || !/^(?:\/(?!\/)|https?:\/\/)/i.test(path) || /[\x00-\x1f\\]/.test(path)) return null
  try {
    const url = new URL(path, origin)
    return url.origin === origin && !url.username && !url.password ? url.href : null
  } catch {
    return null
  }
}

export function route(hash: string) {
  const [page, value, previous, ...extra] = hash.slice(1).split('/')
  const detail = page === 'product'
  const group = (detail ? previous : page === 'shop' ? value : '') || ''
  const valid = !extra.length && (!group || groups.some(g=>slug(g)===group)) &&
    (detail ? /^[1-9]\d*$/.test(value) && positive(Number(value))
      : page === 'shop' ? previous === undefined
      : ['', 'home', 'categories', 'story'].includes(page) && value === undefined)
  return { valid, group, id: detail && valid ? Number(value) : null,
    target: !valid || detail ? 'shop' : page || 'home' }
}
