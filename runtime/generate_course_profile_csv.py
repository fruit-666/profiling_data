import csv
import random
from datetime import date, timedelta
from pathlib import Path


OUTPUT_FILE = Path(__file__).with_name("课程画像测试数据.csv")
RANDOM_SEED = 20260806
BASE_ROWS = 500

DEPARTMENTS = {
    "计算机学院": ["数据科学", "人工智能", "软件工程", "网络空间安全"],
    "经济管理学院": ["市场营销", "财务管理", "数字经济", "供应链管理"],
    "外国语学院": ["商务英语", "日语", "翻译"],
    "理学院": ["应用数学", "统计学", "物理学"],
    "人文学院": ["汉语言文学", "新闻传播", "历史学"],
}
COURSES = [
    ("Python程序设计", "专业基础课"),
    ("数据结构与算法", "专业核心课"),
    ("机器学习导论", "专业核心课"),
    ("数据库系统", "专业核心课"),
    ("大学英语", "公共基础课"),
    ("高等数学", "公共基础课"),
    ("创新创业实践", "实践课"),
    ("数字化营销", "专业选修课"),
    ("中国传统文化", "通识选修课"),
    ("学术写作", "通识选修课"),
]
TEACHERS = ["张伟", "王芳", "李娜", "刘洋", "陈晨", "杨帆", "赵敏", "周强", "吴桐", "郑洁"]
TEACHING_METHODS = ["线下讲授", "线上直播", "混合式教学", "项目制教学", "翻转课堂"]
ASSESSMENT_METHODS = ["闭卷考试", "开卷考试", "课程论文", "项目答辩", "过程性考核"]
PLATFORMS = ["学习通", "雨课堂", "智慧树", "学校LMS", "无"]
COMMENTS = [
    "案例丰富，能够联系实际。",
    "作业量适中，希望增加上机实践。",
    "课程难度较高，但收获很大。",
    "讲解清晰，课堂互动充分。",
    "部分章节进度偏快，需要更多复习资料。",
    "小组项目分工明确，提升了协作能力。",
    "暂无评价",
    "",
]


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def build_row(index, randomizer):
    department = randomizer.choice(list(DEPARTMENTS))
    major = randomizer.choice(DEPARTMENTS[department])
    course_name, course_type = randomizer.choice(COURSES)
    credits = randomizer.choice([1.0, 1.5, 2.0, 2.5, 3.0, 4.0])
    total_hours = int(credits * randomizer.choice([16, 18]))
    selected = randomizer.randint(18, 180)
    completion_rate = clamp(randomizer.gauss(0.91, 0.08), 0.45, 1.0)
    completed = round(selected * completion_rate)
    average_score = clamp(randomizer.gauss(78, 9), 42, 98)
    pass_rate = clamp((average_score - 35) / 55 + randomizer.gauss(0, 0.06), 0.35, 1.0)
    satisfaction = clamp(randomizer.gauss(4.2, 0.55), 1.0, 5.0)
    start_date = date(2024, 2, 26) + timedelta(days=randomizer.randint(0, 420))

    row = {
        "课程编号": f"KC{10000 + index}",
        "课程名称": course_name,
        "课程类别": course_type,
        "开课院系": department,
        "适用专业": major,
        "授课教师": randomizer.choice(TEACHERS),
        "教师工号": f"T{randomizer.randint(1001, 1060)}",
        "学年": randomizer.choice(["2023-2024", "2024-2025", "2025-2026"]),
        "学期": randomizer.choice(["第一学期", "第二学期", "夏季学期"]),
        "课程层次": randomizer.choice(["本科", "本科", "本科", "研究生"]),
        "学分": credits,
        "总课时": total_hours,
        "理论课时": round(total_hours * randomizer.choice([0.5, 0.6, 0.75, 1.0])),
        "实践课时": "",
        "教学方式": randomizer.choice(TEACHING_METHODS),
        "考核方式": randomizer.choice(ASSESSMENT_METHODS),
        "在线平台": randomizer.choice(PLATFORMS),
        "选课人数": selected,
        "完成人数": completed,
        "平均成绩": round(average_score, 1),
        "成绩中位数": round(clamp(average_score + randomizer.gauss(1, 2), 40, 100), 1),
        "成绩标准差": round(clamp(randomizer.gauss(10, 2.5), 3, 20), 1),
        "及格率": round(pass_rate, 4),
        "优秀率": round(clamp((average_score - 65) / 55 + randomizer.gauss(0, 0.04), 0, 0.65), 4),
        "出勤率": round(clamp(randomizer.gauss(0.9, 0.07), 0.5, 1.0), 4),
        "作业提交率": round(clamp(randomizer.gauss(0.88, 0.1), 0.35, 1.0), 4),
        "课程满意度": round(satisfaction, 1),
        "评价人数": randomizer.randint(max(1, completed // 3), max(2, completed)),
        "是否精品课程": randomizer.choice(["是", "否", "否", "否"]),
        "课程标签": randomizer.choice(["高阶性;创新性", "产教融合", "双语教学", "校企合作", "基础能力", ""]),
        "开课日期": start_date.isoformat(),
        "结课日期": (start_date + timedelta(days=randomizer.choice([35, 70, 105, 126]))).isoformat(),
        "课程评价": randomizer.choice(COMMENTS),
        "数据更新时间": "2026-08-06 10:30:00",
    }
    row["实践课时"] = total_hours - row["理论课时"]

    # Deliberately inject representative data-quality problems for profiling tests.
    if index % 37 == 0:
        row["授课教师"] = ""
    if index % 53 == 0:
        row["平均成绩"] = 108.0
    if index % 71 == 0:
        row["选课人数"] = -5
    if index % 89 == 0:
        row["课程满意度"] = 6.0
    if index % 97 == 0:
        row["开课日期"] = "2025/13/40"
    if index % 101 == 0:
        row["及格率"] = "未知"
    return row


def main():
    randomizer = random.Random(RANDOM_SEED)
    rows = [build_row(index, randomizer) for index in range(1, BASE_ROWS + 1)]
    rows.extend(dict(rows[index]) for index in [4, 19, 88, 156, 301])

    with OUTPUT_FILE.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} rows and {len(rows[0])} columns: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()