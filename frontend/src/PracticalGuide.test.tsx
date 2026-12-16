import {afterEach,expect,it} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {PracticalGuide} from './PracticalGuide'
import {routeOperations} from './Access'
afterEach(cleanup)
it('opens the practical guide with chapter navigation and a printable download',()=>{
 location.hash='#practical-guide';render(<PracticalGuide/> )
 expect(screen.getByRole('link',{name:'↓ Download PDF'}).getAttribute('href')).toBe('/documents/vizflow-opssim-practical-guide.pdf')
 expect(routeOperations['#practical-guide']).toBe('guide.view')
 fireEvent.change(screen.getByLabelText('Practical guide chapter'),{target:{value:'14'}})
 expect(screen.getByRole('img',{name:'Guide chapter 14: Explain monthly results'}).getAttribute('src')).toContain('page-14.png')
 expect(screen.getByRole('navigation',{name:'Breadcrumb'}).textContent).toContain('A practical guide')
})
