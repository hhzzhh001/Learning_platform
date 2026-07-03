import os
# 项目根目录下的data总文件夹
_current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir_path = os.path.join(_current_dir, 'data')

# data/custom_data 自定义数据文件夹
custom_data_dir_path = os.path.join(root_dir_path, 'custom_data')

# 词典目录 data/custom_data/dictionary
dict_dir_path = os.path.join(custom_data_dir_path, 'dictionary')
# 课程自定义分词词典：data/custom_data/dictionary/course_dict.txt
course_dict_dir_path = os.path.join(dict_dir_path, 'course_dict.txt')

# 问题相关总目录 data/custom_data/question
question_dir_path = os.path.join(custom_data_dir_path, 'question')
# 问题分类模板文件：data/custom_data/question/question_classification.txt
question_classification_dir_path = os.path.join(question_dir_path, 'question_classification.txt')
# 自动生成词表文件：data/custom_data/question/vocabulary.txt
vocabulary_dir_path = os.path.join(question_dir_path, 'vocabulary.txt')
# 训练文本存放目录：data/custom_data/question/detailed_questions
detailed_questions_dir_path = os.path.join(question_dir_path, 'detailed_questions')

# 停用词文件：data/stopwords.txt
stop_words_dir_path = os.path.join(root_dir_path, 'stopwords.txt')