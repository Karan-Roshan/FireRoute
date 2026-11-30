/**
 * The routing algorithms the dispatcher can choose, and their spelled-out names.
 *
 * Exposed because comparing them is part of what this project is for: all three
 * run on the same road network and should reach the same station, differing in
 * how much of the graph they explore to get there.
 */

export const ALGORITHMS = [
  { value: 'DIJKSTRA', label: 'Dijkstra' },
  { value: 'A_STAR', label: 'A*' },
  { value: 'AUTOMATIC', label: 'Automatic' },
]

/** Spelled out where there is room; the select itself stays short. */
export const ALGORITHM_FULL_FORM = {
  'A*': 'A-star, heuristic-guided',
  Dijkstra: 'uniform-cost search',
  Haversine: 'straight-line baseline',
  // Not one of the choices above: when the routing provider measures the
  // candidates, it is what actually produced the reported figures, and the
  // result says so rather than naming an algorithm that did not decide.
  OSRM: 'Open Source Routing Machine',
}
