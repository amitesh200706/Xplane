const paths = {
  layers: 'm3 7 9-5 9 5-9 5z M3 12l9 5 9-5 M3 17l9 5 9-5',
  folder: 'M3 7V5h6l2 3h10v11H3z',
  upload: 'M12 16V4m-5 5 5-5 5 5 M4 15v5h16v-5',
  file: 'M6 3h8l4 4v14H6z M14 3v5h4 M9 13h6 M9 16h4',
  code: 'm8 8-4 4 4 4 m8-8 4 4-4 4 m-3-12-2 16',
  sliders: 'M3 7h5m4 0h9 M3 17h11m4 0h3 M8 4v6 M16 14v6',
  plus: 'M12 5v14 M5 12h14',
  more: 'M5 12h.01 M12 12h.01 M19 12h.01',
  moon: 'M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12z',
  sun: 'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
  arrow: 'M5 12h14m-5-5 5 5-5 5',
}
export default function Icon({ name, size = 18 }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}
