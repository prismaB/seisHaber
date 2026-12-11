export const brand = {
  product: 'seisHaber',
  club: 'SEIS',
  logoPath: '' as string,
}

export const localManagement = import.meta.env.DEV &&
  ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)
