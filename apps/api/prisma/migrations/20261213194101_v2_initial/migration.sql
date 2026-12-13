-- CreateTable
CREATE TABLE `v2_users` (
    `id` CHAR(36) NOT NULL,
    `email` VARCHAR(191) NOT NULL,
    `passwordHash` VARCHAR(255) NOT NULL,
    `name` VARCHAR(120) NOT NULL,
    `clubPosition` VARCHAR(120) NOT NULL,
    `role` VARCHAR(16) NOT NULL DEFAULT 'VIEWER',
    `active` BOOLEAN NOT NULL DEFAULT true,
    `createdAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

    UNIQUE INDEX `v2_users_email_key`(`email`),
    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_sessions` (
    `id` VARCHAR(128) NOT NULL,
    `data` LONGTEXT NOT NULL,
    `expiresAt` DATETIME(3) NOT NULL,

    INDEX `v2_sessions_expiresAt_idx`(`expiresAt`),
    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_sources` (
    `id` CHAR(36) NOT NULL,
    `externalId` VARCHAR(32) NOT NULL,
    `username` VARCHAR(32) NOT NULL,
    `displayName` VARCHAR(120) NOT NULL,
    `accountUrl` VARCHAR(255) NOT NULL,
    `enabled` BOOLEAN NOT NULL DEFAULT true,
    `intervalMinutes` INTEGER NOT NULL DEFAULT 60,
    `lastAttemptAt` DATETIME(3) NULL,
    `lastSuccessAt` DATETIME(3) NULL,
    `lastError` TEXT NULL,
    `leaseUntil` DATETIME(3) NULL,
    `cursor` VARCHAR(32) NULL,
    `createdBy` CHAR(36) NOT NULL,
    `createdAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updatedAt` DATETIME(3) NOT NULL,

    UNIQUE INDEX `v2_sources_externalId_key`(`externalId`),
    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_news` (
    `id` CHAR(36) NOT NULL,
    `externalPostId` VARCHAR(32) NOT NULL,
    `sourceId` CHAR(36) NOT NULL,
    `content` TEXT NOT NULL,
    `url` VARCHAR(255) NOT NULL,
    `publishedAt` DATETIME(3) NOT NULL,
    `collectedAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `status` VARCHAR(16) NOT NULL DEFAULT 'NEW',
    `saved` BOOLEAN NOT NULL DEFAULT false,

    UNIQUE INDEX `v2_news_externalPostId_key`(`externalPostId`),
    INDEX `v2_news_publishedAt_id_idx`(`publishedAt`, `id`),
    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_summaries` (
    `id` CHAR(36) NOT NULL,
    `newsId` CHAR(36) NOT NULL,
    `title` TEXT NOT NULL,
    `body` TEXT NOT NULL,
    `editedTitle` TEXT NULL,
    `editedBody` TEXT NULL,
    `provider` VARCHAR(64) NOT NULL,
    `version` VARCHAR(64) NOT NULL,
    `createdBy` CHAR(36) NOT NULL,
    `createdAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updatedAt` DATETIME(3) NOT NULL,

    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_activity_logs` (
    `id` CHAR(36) NOT NULL,
    `userId` CHAR(36) NULL,
    `action` VARCHAR(64) NOT NULL,
    `resourceType` VARCHAR(64) NOT NULL DEFAULT 'APPLICATION',
    `metadata` JSON NULL,
    `targetId` VARCHAR(64) NULL,
    `createdAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

    INDEX `v2_activity_logs_createdAt_idx`(`createdAt`),
    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_collection_runs` (
    `id` CHAR(36) NOT NULL,
    `sourceId` CHAR(36) NOT NULL,
    `status` VARCHAR(16) NOT NULL,
    `startedAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `finishedAt` DATETIME(3) NULL,
    `fetchedCount` INTEGER NOT NULL DEFAULT 0,
    `insertedCount` INTEGER NOT NULL DEFAULT 0,
    `duplicateCount` INTEGER NOT NULL DEFAULT 0,
    `error` TEXT NULL,

    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_summarization_jobs` (
    `id` CHAR(36) NOT NULL,
    `newsId` CHAR(36) NOT NULL,
    `createdBy` CHAR(36) NOT NULL,
    `status` VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    `error` TEXT NULL,
    `activeKey` CHAR(36) NULL,
    `createdAt` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updatedAt` DATETIME(3) NOT NULL,

    UNIQUE INDEX `v2_summarization_jobs_activeKey_key`(`activeKey`),
    INDEX `v2_summarization_jobs_newsId_createdAt_idx`(`newsId`, `createdAt`),
    PRIMARY KEY (`id`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- CreateTable
CREATE TABLE `v2_settings` (
    `key` VARCHAR(64) NOT NULL,
    `value` JSON NOT NULL,
    `updatedAt` DATETIME(3) NOT NULL,

    PRIMARY KEY (`key`)
) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- AddForeignKey
ALTER TABLE `v2_news` ADD CONSTRAINT `v2_news_sourceId_fkey` FOREIGN KEY (`sourceId`) REFERENCES `v2_sources`(`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE `v2_summaries` ADD CONSTRAINT `v2_summaries_newsId_fkey` FOREIGN KEY (`newsId`) REFERENCES `v2_news`(`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
