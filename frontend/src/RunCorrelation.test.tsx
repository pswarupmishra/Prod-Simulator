import {afterEach,expect,it} from 'vitest'
import {cleanup,render,screen} from '@testing-library/react'
import {pearson,RunCorrelation,correlationInference} from './RunCorrelation'
afterEach(cleanup)
it('screens preservation deterministically without claiming statistical proof',()=>{
 const c=(r:number|null,n=40)=>({r,n})
 expect(correlationInference(c(.8),c(.7),c(.75)).status).toBe('consistent')
 expect(correlationInference(c(.8),c(.2),c(.7)).status).toBe('review')
 expect(correlationInference(c(.1),c(-.1),c(0)).text).toContain('reverses direction')
 expect(correlationInference(c(.01),c(-.01),c(0)).status).toBe('consistent')
 expect(correlationInference(c(null),c(.7),c(.8)).status).toBe('unavailable')
 expect(correlationInference(c(.8),c(.7,10),c(.75)).text).toContain('Fewer than 30')
})
it('calculates pairwise Pearson correlation and rejects missing or constant data',()=>{
 expect(pearson([[1,2],[2,4],[3,6],[null,8],['4',8]])).toEqual({n:3,r:1})
 expect(pearson([[1,6],[2,4],[3,2]]).r).toBe(-1)
 expect(pearson([[1,2],[1,4],[1,6]]).r).toBeNull()
 expect(pearson([[1,2],[2,4]]).r).toBeNull()
})
it('shows all three scopes using date-matched prediction medians',()=>{
 render(<RunCorrelation history={[{date:'1',x:1,y:2},{date:'2',x:2,y:4},{date:'3',x:3,y:6}]} inputs={[{date:'4',x:4},{date:'5',x:5},{date:'6',x:6}]} predictions={[{date:'6',y:{median:12}},{date:'4',y:{median:8}},{date:'5',y:{median:10}}]} x={[{id:'x',name:'Supply'}]} y={[{id:'y',name:'Production'}]} code="PRED-1"/> )
 expect(screen.getByText('All data')).toBeTruthy();expect(screen.getByText('Historical data')).toBeTruthy();expect(screen.getByText('Simulation data')).toBeTruthy()
 expect(screen.getAllByText('1.000')).toHaveLength(3)
 expect(screen.getByText('n = 6')).toBeTruthy()
})
