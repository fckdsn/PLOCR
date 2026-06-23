-- Dla istniejacej bazy (jesli procedures juz utworzona bez active_manual):
USE hospital_docs;
ALTER TABLE procedures
    ADD COLUMN active_manual TINYINT(1) NOT NULL DEFAULT 0
        COMMENT '1 = status aktywnosci ustawiony recznie'
        AFTER is_active;
