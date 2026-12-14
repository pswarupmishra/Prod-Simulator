import {describe,expect,it} from 'vitest'
import {boundedSampler,defaultParameters,distributions} from './distributions'

function seeded(){let seed=1729;return()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return (seed+.5)/4294967296}}

describe('bounded distribution sampling',()=>{
  for(const distribution of distributions){it(`${distribution.name} respects bounds and discrete support`,()=>{
    const min=distribution.id==='bernoulli'?0:1,max=distribution.id==='bernoulli'?1:10
    const sample=boundedSampler(distribution.id,min,max,defaultParameters(distribution.id,min,max),seeded())
    const values=Array.from({length:1000},sample)
    expect(values.every(value=>Number.isFinite(value)&&value>=min&&value<=max)).toBe(true)
    if(distribution.discrete)expect(values.every(Number.isInteger)).toBe(true)
  })}
  it('retains the standard chi-square mean for 4 degrees of freedom',()=>{
    const sample=boundedSampler('chi-square',0,40,defaultParameters('chi-square',0,40),seeded())
    const mean=Array.from({length:20000},sample).reduce((a,b)=>a+b,0)/20000
    expect(mean).toBeCloseTo(4,1)
  })
  it('retains the specified normal mean and deviation within wide bounds',()=>{
    const sample=boundedSampler('normal',-6,6,{location:0,scale:1},seeded())
    const values=Array.from({length:20000},sample),mean=values.reduce((a,b)=>a+b,0)/values.length
    expect(Math.abs(mean)).toBeLessThan(.03)
    const variance=values.reduce((a,b)=>a+(b-mean)**2,0)/values.length
    expect(Math.abs(variance-1)).toBeLessThan(.04)
  })
  it('rejects impossible discrete support and invalid parameters',()=>{
    expect(()=>boundedSampler('bernoulli',2,10,{probability:.5})).toThrow()
    expect(()=>boundedSampler('normal',0,10,{location:5,scale:0})).toThrow()
    expect(()=>boundedSampler('triangular',0,10,{mode:12})).toThrow()
    expect(()=>boundedSampler('uniform',10,0,{})).toThrow()
  })
  it('allows constant historical ranges',()=>{expect(boundedSampler('uniform',0,0,{})()).toBe(0)})
})
