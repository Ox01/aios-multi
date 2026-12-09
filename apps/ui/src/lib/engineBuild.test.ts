import { describe, expect, it } from 'vitest'
import { gpuBuildName, onGpuBuild } from './words'

describe('engine build wording (ADR 0018)', () => {
  it('counts every GPU build as on the graphics card', () => {
    expect(onGpuBuild('vulkan')).toBe(true)
    expect(onGpuBuild('metal')).toBe(true)
    expect(onGpuBuild('cpu')).toBe(false)
    expect(onGpuBuild(null)).toBe(false)
  })

  it('names the GPU build the engine reports', () => {
    expect(gpuBuildName('metal')).toBe('Metal')
    expect(gpuBuildName('vulkan')).toBe('Vulkan')
  })
})
