import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.js'],
    // Coverage instrumentation slows tests that type rows key by key (ManualEntry took 5.08 s under
    // coverage in Docker against the 5 s default). A hung test still fails, after 15 s.
    testTimeout: 15000,
    // COMP 425 Milestone 5-6: branch coverage at least 70% on core modules. `npm run test:coverage`
    // measures every source file; branches are reported and enforced separately from lines,
    // statements and functions. Only test files and the test setup are left out.
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{js,jsx}'],
      exclude: ['src/**/*.test.{js,jsx}', 'src/test-setup.js'],
      reporter: ['text', 'json-summary'],
      reportsDirectory: 'coverage',
      thresholds: { branches: 70 },
    },
  },
})
