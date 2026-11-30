/**
 * Fire truck crews.
 *
 * The backend has no driver roster yet, so crews are made up here: each found
 * route dispatches the next truck (FireTruck 1, 2, 3, ...) with a driver and
 * contact drawn at random.
 */

const DRIVERS = [
  'Rajesh Kumar',
  'Amit Sharma',
  'Suresh Yadav',
  'Vikram Singh',
  'Manoj Verma',
  'Sandeep Chauhan',
  'Rahul Mehta',
  'Deepak Rawat',
  'Anil Choudhary',
  'Pradeep Malik',
  'Arjun Thakur',
  'Naveen Joshi',
  'Harish Bhatia',
  'Ramesh Gupta',
  'Sunil Pandey',
  'Ajay Tiwari',
  'Kuldeep Saini',
  'Mukesh Rana',
  'Gaurav Dubey',
  'Pankaj Mishra',
]

// Invented sample numbers for a demo roster - not real crew contacts.
const CONTACTS = [
  '+91 98110 42375',
  '+91 98731 60482',
  '+91 99581 27346',
  '+91 97170 85213',
  '+91 98990 31657',
  '+91 88003 74921',
  '+91 99103 58264',
  '+91 98189 40736',
  '+91 70420 63518',
  '+91 98711 29584',
  '+91 99990 47162',
  '+91 81302 95847',
  '+91 98100 63729',
  '+91 95600 18435',
  '+91 98680 52913',
  '+91 99715 36840',
  '+91 87500 41296',
  '+91 98183 74652',
  '+91 99536 20187',
  '+91 96501 83724',
]

const pick = (list) => list[Math.floor(Math.random() * list.length)]

/** A driver and contact drawn at random, independently of each other. */
export function randomCrew() {
  return { driver: pick(DRIVERS), contact: pick(CONTACTS) }
}

/** The truck at `index` (0 = FireTruck 1). */
export function truckFor(index) {
  return `FireTruck ${index + 1}`
}
