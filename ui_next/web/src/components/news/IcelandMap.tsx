import { Link } from 'react-router'
import type { Location, PlaceCount } from '@/api/types'
import iceland from '@/assets/iceland.json'
import { useTooltip } from '@/components/ui/useTooltip'
import { namePath } from '@/routes'
import { formatArticleCount } from '@/utils/format'
import styles from './IcelandMap.module.css'

const MARGIN = 6
const MAX_RADIUS = 20

/** Coordinates in the outline's own system: an equirectangular projection, where k
    corrects for the length of a degree of longitude this far north */
const project = ({ lat, lon }: Location) => ({
  x: (lon - iceland.lon0) * iceland.k * iceland.s,
  y: (iceland.lat1 - lat) * iceland.s,
})

const isOnMap = (place: Location) => {
  const { x, y } = project(place)
  return x >= 0 && x <= iceland.w && y >= 0 && y <= iceland.h
}

/** Places in Iceland, with larger dots for those that are more in the news */
export function IcelandMap({ places }: { places: PlaceCount[] }) {
  const { tipProps, tooltip } = useTooltip()
  // Draw the largest last, on top of the small ones that crowd around Reykjavík
  const shown = places.filter(isOnMap).toSorted((a, b) => a.count - b.count)
  const viewBox = [-MARGIN, -MARGIN, iceland.w + 2 * MARGIN, iceland.h + 2 * MARGIN].join(' ')
  return (
    <>
      <svg
        className={styles.map}
        viewBox={viewBox}
        role="group"
        aria-label="Kort af Íslandi með stöðum úr fréttum"
      >
        <path d={iceland.d} />
        {shown.map((place) => {
          const { x, y } = project(place)
          const label = `${place.name}: ${formatArticleCount(place.count)}`
          return (
            <Link
              key={place.name}
              to={namePath('place', place.name)}
              aria-label={label}
              {...tipProps(label)}
            >
              <circle className={styles.target} cx={x} cy={y} r="17" />
              <circle
                className={styles.dot}
                cx={x}
                cy={y}
                r={Math.min(MAX_RADIUS, 5 + 1.4 * Math.sqrt(place.count))}
              />
            </Link>
          )
        })}
      </svg>
      {tooltip}
    </>
  )
}
