import { collectArs } from "./ars.js";
import { db } from "./database/database.js";
collectArs(true)
  .then((result) =>
    console.log(result ?? "Kaynak kapalı veya toplama sürüyor."),
  )
  .finally(() => db.$disconnect());
