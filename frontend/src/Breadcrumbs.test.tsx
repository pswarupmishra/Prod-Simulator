import {afterEach,expect,it} from 'vitest'
import {cleanup,render,screen} from '@testing-library/react'
import {Breadcrumbs} from './Breadcrumbs'
afterEach(()=>{cleanup();location.hash=''})
it('shows the correct workbook hierarchy with a home link and current page',()=>{location.hash='#workbook';render(<Breadcrumbs/>);expect(screen.getByRole('navigation',{name:'Breadcrumb'})).toBeTruthy();expect(screen.getByRole('link',{name:'Workbook home'}).getAttribute('href')).toBe('#workbook');expect(screen.getByText('Workbook').getAttribute('aria-current')).toBe('page');expect(screen.queryByText('HSM-2')).toBeNull()})
it('uses Project settings rather than a hardcoded project for KPI mapping',()=>{location.hash='#mapping';render(<Breadcrumbs/>);expect(screen.getByText('Project settings')).toBeTruthy();expect(screen.getByText('KPI Mapping').getAttribute('aria-current')).toBe('page')})
