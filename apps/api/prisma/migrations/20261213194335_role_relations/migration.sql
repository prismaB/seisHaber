/*
  Warnings:

  - You are about to alter the column `role` on the `v2_users` table. The data in that column could be lost. The data in that column will be cast from `VarChar(16)` to `Enum(EnumId(0))`.

*/
-- AlterTable
ALTER TABLE `v2_users` MODIFY `role` ENUM('ADMIN', 'EDITOR', 'VIEWER') NOT NULL DEFAULT 'VIEWER';

-- AddForeignKey
ALTER TABLE `v2_sources` ADD CONSTRAINT `v2_sources_createdBy_fkey` FOREIGN KEY (`createdBy`) REFERENCES `v2_users`(`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE `v2_summaries` ADD CONSTRAINT `v2_summaries_createdBy_fkey` FOREIGN KEY (`createdBy`) REFERENCES `v2_users`(`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE `v2_activity_logs` ADD CONSTRAINT `v2_activity_logs_userId_fkey` FOREIGN KEY (`userId`) REFERENCES `v2_users`(`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE `v2_summarization_jobs` ADD CONSTRAINT `v2_summarization_jobs_createdBy_fkey` FOREIGN KEY (`createdBy`) REFERENCES `v2_users`(`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
