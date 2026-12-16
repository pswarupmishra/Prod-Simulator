import {afterEach,expect,it} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {SolutionOverview} from './SolutionOverview'
import {routeOperations} from './Access'
afterEach(cleanup)
it('provides an embedded and downloadable executive document with documentation access',()=>{
 location.hash='#solution-overview'
 render(<SolutionOverview/> )
 const download=screen.getByRole('link',{name:'↓ Download PDF'})
 expect(download.getAttribute('href')).toBe('/documents/vizflow-opssim-solution-overview.pdf')
 expect(download.getAttribute('download')).toBe('VizFlow-OpsSim-Solution-Overview.pdf')
 expect(screen.getByRole('img',{name:'Slide 1: Executive overview'}).getAttribute('src')).toContain('page-1.png')
 fireEvent.change(screen.getByLabelText('Overview slide'),{target:{value:'5'}})
 expect(screen.getByRole('img',{name:'Slide 5: Input population methods'})).toBeTruthy()
 expect(screen.getByRole('navigation',{name:'Breadcrumb'}).textContent).toContain('Solution Overview')
 expect(routeOperations['#solution-overview']).toBe('guide.view')
})
