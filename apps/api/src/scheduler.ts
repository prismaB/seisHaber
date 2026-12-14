import { Injectable } from "@nestjs/common";
import { Interval } from "@nestjs/schedule";
import { collectArs } from "./ars.js";
@Injectable()
export class CollectionScheduler {
  @Interval(60000) async tick() {
    await collectArs();
  }
}
