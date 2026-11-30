import { DEPARTMENTS } from '../../lib/extra'
import type { Department } from '../../types'

/** Filter-chip labels (Trace/District): short names, Animal Husbandry spelled out. */
export const DEPT_CHIPS: { id: Department; label: string }[] = DEPARTMENTS.map((x) => ({ id: x.id, label: x.id === 'animal_husbandry' ? 'Animal Husbandry' : x.short }))
