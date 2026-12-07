-- Catalog: students (pseudonym only), classes, and works.
-- Never store a child's real name. Works must be joined to a student
-- with consent_status = 'granted' before they are shown.
CREATE TABLE IF NOT EXISTS students (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE CHECK (length(code) BETWEEN 2 AND 16),
  consent_status TEXT NOT NULL CHECK (consent_status IN ('granted', 'denied', 'unknown')),
  consent_source TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS classes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE,
  name_en TEXT NOT NULL,
  name_zh TEXT NOT NULL,
  age_band TEXT,
  schedule_text TEXT
);
CREATE TABLE IF NOT EXISTS works (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE,
  student_id INTEGER NOT NULL REFERENCES students(id),
  class_id INTEGER NOT NULL REFERENCES classes(id),
  title_en TEXT NOT NULL,
  title_zh TEXT NOT NULL,
  caption_en TEXT,
  caption_zh TEXT,
  alt_en TEXT,
  alt_zh TEXT,
  asset_path TEXT,
  is_ai_remix INTEGER NOT NULL DEFAULT 0 CHECK (is_ai_remix IN (0, 1)),
  sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_works_student ON works (student_id);
CREATE INDEX IF NOT EXISTS idx_works_class ON works (class_id);
CREATE INDEX IF NOT EXISTS idx_students_consent ON students (consent_status);

INSERT INTO classes (id, slug, name_en, name_zh, age_band, schedule_text) VALUES
  (1, 'unassigned', 'Unassigned', '未分班', '', 'The captain has not yet mapped works to classes. This is a placeholder.');
INSERT INTO students (id, code, consent_status, consent_source) VALUES
  (1, 'S01', 'granted', 'captain 2026-12-05'),
  (2, 'S02', 'granted', 'captain 2026-12-05'),
  (3, 'S03', 'granted', 'captain 2026-12-05'),
  (4, 'S04', 'granted', 'captain 2026-12-05'),
  (5, 'S05', 'granted', 'captain 2026-12-05'),
  (6, 'S06', 'granted', 'captain 2026-12-05'),
  (7, 'S07', 'granted', 'captain 2026-12-05'),
  (8, 'S08', 'granted', 'captain 2026-12-05'),
  (9, 'S09', 'granted', 'captain 2026-12-05');
INSERT INTO works (id, slug, student_id, class_id, title_en, title_zh, caption_en, caption_zh, alt_en, alt_zh, asset_path, is_ai_remix, sort_order) VALUES
  (1, 'purple-cat-on-turquoise', 1, 1, 'Purple cat on turquoise', '青绿墙上的紫色小猫', 'A spotted purple cat, an orange vase of flowers, and a tiny red house on the wall, framed in yellow hearts.', '一只带黄色斑点的紫色小猫、橙色花瓶里的花，墙上还挂着一幅红房子小画，外面围着黄底爱心边框。', 'A child''s painting of a spotted purple cat on a turquoise wall with an orange vase of flowers, a small framed red house, and a yellow border of pink hearts', '孩子画的青绿色墙前的紫色斑点猫，旁边有橙色花瓶和红房子小画，外框是黄底粉色爱心', 'site/assets/originals/purple-cat-on-turquoise-redacted.jpg', 0, 1),
  (2, 'portrait-with-glasses', 2, 1, 'Portrait with glasses', '戴眼镜的肖像', 'A big-eyed portrait with round glasses, an ice-cream hairclip, a rainbow collar and a tiny cat friend.', '大眼睛、圆眼镜、冰淇淋发夹和彩虹领子，旁边还有一只小猫朋友。', 'A child''s portrait painting of a person with round glasses, an ice cream hairclip, a rainbow collar, and a cat on a bright blue background', '孩子画的戴圆眼镜的人物肖像：冰淇淋发夹、彩虹领子，蓝色背景里还有一只小猫', 'site/assets/originals/portrait-with-glasses-redacted.jpg', 0, 2),
  (3, 'love-mom-portrait', 3, 1, 'Love mom', '爱妈妈', 'A portrait of mom with a sunflower sweater, blue bow, butterflies and a vase of flowers on bright blue.', '穿向日葵毛衣的妈妈，蓝色蝴蝶结、蝴蝶和一瓶花，背景是明亮的蓝色。', 'A child''s portrait of mom with a purple sunflower sweater, a blue bow, butterflies and flowers on a bright blue background, with the words Love mom', '孩子画的妈妈肖像：向日葵毛衣、蓝色蝴蝶结、蝴蝶和花，写着 Love mom', 'site/assets/originals/love-mom-portrait-redacted.jpg', 0, 3),
  (4, 'mothers-day-portrait', 4, 1, 'Mother''s Day portrait', '母亲节肖像', 'Orange glasses, a blue hat, a heart-print sweater and a pink butterfly: a Mother''s Day gift in paint.', '橙色眼镜、蓝色帽子、爱心毛衣和粉色蝴蝶：用颜料画成的母亲节礼物。', 'A child''s Mother''s Day portrait of a woman with orange glasses, a blue hat, a sweater with pink hearts and a pink butterfly on a bright blue background', '孩子画的母亲节肖像：橙色眼镜、蓝色帽子、粉色爱心毛衣和粉色蝴蝶，蓝色背景', 'site/assets/originals/mothers-day-portrait-redacted.jpg', 0, 4),
  (5, 'red-sofa', 5, 1, 'Red sofa, two cats', '红沙发和两只猫', 'A purple wall of petals, an orange spotted rug, and two cats taking over the sofa.', '紫色花瓣墙、橙色波点地毯，两只猫占领了红沙发。', 'A child''s painting of a red sofa, two cats, an orange rug, and a purple wall of petals', '孩子画的红沙发、两只猫、橙色地毯和紫色花瓣墙', 'site/assets/originals/painting-sofa-redacted.jpg', 0, 5),
  (6, 'mid-autumn-lanterns', 6, 1, 'Mid-Autumn lanterns', '中秋灯笼', 'Paper lanterns and two little fish hanging on teal strings against a blue night.', '蓝色夜空下，彩色纸灯笼和两条小鱼挂在青绿色的线上。', 'A child''s Mid-Autumn painting: colorful paper lanterns and two decorative fish hanging on teal strings against a blue field', '孩子画的中秋节作品：彩色纸灯笼和两条小鱼挂在青绿色的线上，背景是蓝色', 'site/assets/originals/painting-lanterns-redacted.jpg', 0, 6),
  (7, 'bow-bedroom', 7, 1, 'Bow bedroom', '蝴蝶结卧室', 'Red bows on a blue wall, a floor of pink hearts, and three small animals.', '蓝墙上的红色蝴蝶结、粉色爱心地板，还有三只小动物。', 'A child''s painting of a bedroom with a bed, red bows on a blue wall, a pink floor of hearts, and three small animals', '孩子画的卧室：床、蓝墙上的红色蝴蝶结、粉色爱心地板和三只小动物', 'site/assets/originals/painting-bedroom-redacted.jpg', 0, 7),
  (8, 'living-room', 8, 1, 'Living room', '客厅', 'Striped walls, a bookshelf, a clock, and a cat on a blue rug.', '条纹墙、书架、挂钟，还有趴在蓝色地毯上的猫。', 'A child''s painting of a colorful living room with a sofa, a bookshelf, and a cat on a blue rug', '孩子画的彩色客厅：沙发、书架和蓝色地毯上的猫', 'site/assets/originals/painting-living-room-redacted.jpg', 0, 8),
  (9, 'night-cafe-study', 9, 1, 'Night café, a master study', '夜间咖啡馆（名作临摹）', 'A student''s study of a famous night café: yellow walls under a starry blue sky.', '学生临摹名作夜间咖啡馆：星空下的黄色墙面。', 'A student''s master study of a night cafe: yellow walls, a starry blue sky, and a green tree', '学生临摹的夜间咖啡馆：黄色墙面、星空和绿树', 'site/assets/originals/painting-cafe-study-redacted.jpg', 0, 9);
