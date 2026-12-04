/* Brand data for the direct-automation emulator (insta/index.html).
   СТО «Автоэлектрик», Минск, ул. Ваупшасова 3Г. Handle is a placeholder (условный): the real account is unknown.
   Symptoms and prices mirror ../data/config.json; all prices are approximate demo values. */
window.BRAND = {
  name: 'Автоэлектрик',
  handle: 'avtoelektrik.minsk',   // условный ник, реальный аккаунт не найден
  handleNote: 'условный ник',
  initials: 'АЭ',
  category: 'СТО · автоэлектрика и диагностика',
  city: 'Минск',
  address: 'Минск, ул. Ваупшасова 3Г',
  phone: '+375 29 376-50-30',
  phoneTel: '+375293765030',
  rating: '★ 4,5 · 46 отзывов в Google',
  // exact hours are unknown: open:0/close:24 keeps the emulator out of "night" mode
  hours: { text: 'часы уточняются, в демо пн-пт 9:00-18:00', open: 0, close: 24 },
  masters: ['мастер-автоэлектрик'],
  masterOnDuty: 'мастер-автоэлектрик',
  currency: 'BYN',
  priceNote: 'Цены диагностики примерные. Ремонт - после диагностики, по согласованию.',

  links: {
    booking: '../site/#book',
    bot: '../bot/',
    back: '../'
  },

  classes: [
    { t: 'Легковая', short: 'Легковая', keys: ['легков', 'седан', 'хэтчбек', 'хетчбек', 'универсал', 'octavia', 'golf', 'astra', 'logan', 'rio', 'polo'] },
    { t: 'Кроссовер / минивэн', short: 'Кроссовер', keys: ['кроссовер', 'внедорож', 'джип', 'минивэн', 'suv', 'tiguan', 'rav4', 'x-trail', 'sportage'] }
  ],

  services: [
    { id: 'nostart', name: 'Диагностика: не заводится', short: 'Не заводится', keys: ['не завод', 'не заводит', 'стартер', 'не крутит', 'не схватыва'], p: [40, 45], dur: '~1 час' },
    { id: 'check', name: 'Диагностика: Check Engine', short: 'Check Engine', keys: ['check', 'чек', 'ошибк', 'горит'], p: [30, 35], dur: '~45 минут' },
    { id: 'battery', name: 'Утечка тока, АКБ', short: 'АКБ', keys: ['акб', 'аккумулят', 'разряжа', 'садится', 'утечк', 'генератор'], p: [45, 50], dur: '~1,5 часа' },
    { id: 'light', name: 'Свет и проводка', short: 'Свет', keys: ['свет', 'фар', 'габарит', 'лампочк', 'проводк'], p: [25, 30], dur: '~45 минут' },
    { id: 'window', name: 'Стеклоподъёмник', short: 'Стеклоподъёмник', keys: ['стеклоподъем', 'стекло', 'окно не'], p: [30, 35], dur: '~1 час' },
    { id: 'heater', name: 'Печка', short: 'Печка', keys: ['печк', 'отопит', 'не греет', 'вентилятор'], p: [35, 40], dur: '~1 час' }
  ],

  times: ['10:00', '11:00', '14:00', '16:00'],

  quick: ['Не заводится, когда можно приехать?', 'Горит Check Engine, сколько стоит?', 'Садится аккумулятор', 'Где вы находитесь?'],

  intents: [
    { keys: ['готова', 'статус', 'когда забрать', 'можно забирать', 'что с машиной'],
      html: '<p>Статус ремонта приходит в Telegram сам: принята → диагностика → цена на согласование → готово.</p>',
      buttons: [{ t: 'Статус в Telegram-боте', href: '../bot/', ext: true }] },
    { keys: ['ссылк', 'сам запишусь', 'онлайн'],
      html: '<p>Запись онлайн: выберите симптом и свободное окно, видео можно прикрепить.</p>',
      buttons: [{ t: 'Записаться на сайте', href: '../site/#book', ext: true }] }
  ],

  text: {
    priceAll: 'Диагностика, примерные цены 👇',
    priceDepends: ', ремонт - после диагностики',
    priceBook: 'Ближайшее окно - чт, 10:00. Записать? Видео со звуком пришлите сюда - мастер посмотрит заранее.',
    hoursWho: 'Сервис работает ',
    photosChip: 'Фото работ',
    photosIntro: 'Так выглядит наша работа 👇',
    photosOutro: 'Время в боксе закрепляем за вами.',
    bookAsk: 'Что с машиной?',
    clsAsk: 'Какая машина?',
    clsLabel: 'Машина',
    btnSite: 'Записаться на сайте',
    btnBot: 'Статус ремонта в Telegram',
    afterBook: 'Статус ремонта и цена на согласование придут в Telegram-бот.',
    commentAsk: 'Что с машиной? Подскажу цену диагностики и ближайшее окно.',
    leadsTitle: 'Заявок за вечер',
    onDuty: 'мастер на месте',
    confirmHello: ', добрый день!',
    pricePrefix: 'от ',
    clsLower: false,
    asideH1: '«Не заводится, когда можно?» - ответ сразу',
    asideLead: 'Цена диагностики, ближайшее окно и ссылка на запись.',
    asideList: '<li><b>Ответ</b> с ценой за 3 секунды</li><li><b>Ссылка</b> на запись в ответе</li><li><b>Заявка</b> сразу у мастера</li>',
    asideHint: 'Нажмите «Смотреть сценарий». Демо, цены примерные, ник условный.'
  },

  works: [
    { src: '../img/diag.jpg', cap: 'Компьютерная диагностика' },
    { src: '../img/fuse.jpg', cap: 'Блок предохранителей' },
    { src: '../img/light.jpg', cap: 'Свет: замена лампы' },
    { src: '../img/wiring.jpg', cap: 'Проводка и блоки' }
  ],

  story: {
    img: '../img/dash.jpg',
    text: 'Горит ошибка на панели? Диагностика ~45 минут',
    service: 'check',
    reply: 'А на кроссовер сколько?',
    cls: 1
  },

  post: {
    img: '../img/fuse.jpg',
    caption: 'Не заводится, садится АКБ, не работает свет - найдём причину. Запись на время, ул. Ваупшасова 3Г.',
    likes: 24,
    comments: [{ u: 'sergei.octavia', t: 'а печку смотрите?' }],
    comment: 'цена диагностики?',
    service: 'nostart'
  },

  demo: {
    start: '18:12',
    autoText: 'Не заводится, когда можно приехать?',
    client: { name: 'Андрей', handle: 'andrei.octavia', initials: 'А', phone: '+375 29 615-48-20' }
  },

  // demo leads (invented, for the master tab)
  leads: [
    { name: 'Сергей', handle: 'serg.astra', initials: 'С', src: 'direct', time: '17:40', svc: 'battery', cls: 0, day: 1, at: '10:00',
      phone: '+375 29 703-11-58', status: 'new', quote: 'За ночь садится аккумулятор, когда можно?' },
    { name: 'Ольга', handle: 'olga.rio', initials: 'О', src: 'comment', time: '17:16', svc: 'check', cls: 0,
      status: 'new', quote: 'цена?', note: 'Получила цены в директ, пока без записи' },
    { name: 'Павел', handle: 'pavel.tiguan', initials: 'П', src: 'story', time: '16:34', svc: 'check', cls: 1, day: 2, at: '14:00',
      phone: '+375 44 582-90-17', status: 'ok', quote: 'А на кроссовер сколько?' },
    { name: 'Игорь', handle: 'igor.logan', initials: 'И', src: 'direct', time: '16:08', svc: 'light', cls: 0,
      phone: '+375 33 240-66-91', status: 'no', quote: 'Не горит ближний свет', note: 'Купил лампу сам, запись не нужна' }
  ]
};
