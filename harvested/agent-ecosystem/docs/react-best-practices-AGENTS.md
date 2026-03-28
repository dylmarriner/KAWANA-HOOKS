# React Best Practices

Comprehensive performance optimization guidance for React and Next.js applications.

## Focus areas

- Eliminate async waterfalls
- Optimize bundle size
- Reduce server-side serialization overhead
- Deduplicate client-side fetching
- Prevent unnecessary re-renders
- Improve rendering performance

## Representative rules

- Defer await until needed
- Use `Promise.all()` for independent operations
- Avoid barrel-file imports
- Use dynamic imports for heavy components
- Use `React.cache()` for per-request deduplication where appropriate
- Use functional `setState` updates
- Use `content-visibility` for long lists
- Prefer `Set`/`Map` for repeated lookups
