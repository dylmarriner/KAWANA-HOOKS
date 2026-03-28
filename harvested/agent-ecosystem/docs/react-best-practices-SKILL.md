---
name: react-best-practices
description: React and Next.js performance optimization guidelines from Vercel Engineering. Use when writing, reviewing, or refactoring React/Next.js code to ensure optimal performance patterns.
license: MIT
---

# React Best Practices

Reference this skill when:
- Writing React components or Next.js pages
- Optimizing bundle size
- Reviewing performance issues
- Refactoring React/Next.js code

## Priority areas

1. Eliminating waterfalls
2. Bundle size optimization
3. Server-side performance
4. Client-side data fetching
5. Re-render optimization
6. Rendering performance
7. JavaScript hot-path performance
8. Advanced patterns

## Example rules

- Use `Promise.all()` for independent async work
- Avoid barrel imports for large packages
- Lazy-load heavy components with dynamic imports
- Use functional `setState` updates
- Prefer immutable array methods like `toSorted()`
