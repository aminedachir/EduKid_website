// "2026-12-28" -> "28/12/2026", without any time-zone shift.
export const formatDate=(iso:string)=>iso.split('-').reverse().join('/');
