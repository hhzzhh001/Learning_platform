import jieba
import numpy as np
import os
import joblib
from jieba import posseg
# 两个贝叶斯同时导入
from sklearn.naive_bayes import GaussianNB, MultinomialNB
from data_setting import *
from helper import *


class NBmodel:
    def __init__(self):
        jieba.load_userdict(course_dict_dir_path)
        self.stopwords = []
        self.vocabulary = self.load_vocabulary()
        self.model = None  # 初始化置空，不在__init__提前训练，优化启动速度

    # 容错加载停用词，文件不存在仅警告
    def load_stop_words(self):
        self.stopwords.clear()
        if os.path.exists(stop_words_dir_path):
            for word in helper.read_file(stop_words_dir_path):
                w = word.strip()
                if w:
                    self.stopwords.append(w)
        else:
            print("警告：停用词文件不存在，不启用停用词过滤")

    def save_vocabulary_to_file(self):
        self.load_stop_words()
        train_list = []
        # w覆盖写入，保证每次训练词表唯一，维度对齐
        with open(vocabulary_dir_path, 'w', encoding='utf-8') as f:
            for file in os.listdir(detailed_questions_dir_path):
                file_path = os.path.join(detailed_questions_dir_path, file)
                if os.path.isdir(file_path):
                    continue
                for line in helper.read_file(file_path):
                    terms = posseg.cut(line)
                    for term in terms:
                        w = term.word.strip()
                        if not w or w in train_list or w in self.stopwords or w == ' ':
                            continue
                        train_list.append(w)
                        f.write(w + '\n')

    def load_vocabulary(self):
        vocabulary = {}
        if not os.path.exists(vocabulary_dir_path):
            self.save_vocabulary_to_file()
        index = 0
        for line in helper.read_file(vocabulary_dir_path):
            w = line.strip()
            if w and w not in vocabulary:
                vocabulary[w] = index
                index += 1
        return vocabulary

    def sentence_to_array(self, line):
        vector = [0] * len(self.vocabulary)
        terms = posseg.cut(line)
        for term in terms:
            word = term.word.strip()
            if word in self.vocabulary:
                vector[self.vocabulary[word]] = 1
        return vector

    def load_classifier_model(self):
        # 文本0-1离散特征 优先 MultinomialNB，注释掉GaussianNB
        model = MultinomialNB()
        # model = GaussianNB()

        X = []
        y = []
        for file in os.listdir(detailed_questions_dir_path):
            file_path = os.path.join(detailed_questions_dir_path, file)
            if os.path.isdir(file_path):
                continue
            filename = os.path.basename(file_path)
            # 文件名格式校验，防止分割越界
            if '【' not in filename or '】' not in filename:
                print(f"跳过非法文件：{filename}")
                continue
            split_right = filename.split('】')[0]
            num_part = split_right.split('【')[-1].strip()
            if not num_part.isdigit():
                print(f"跳过标签非数字文件：{filename}")
                continue
            label = int(num_part)
            # 逐行转向量存入列表
            for line in helper.read_file(file_path):
                vec = self.sentence_to_array(line.strip())
                X.append(vec)
                y.append(label)

        if len(X) == 0:
            raise Exception("无训练数据，请检查detailed_questions文件夹文件命名")
        # 一次性转矩阵，修复空np.append维度错乱问题
        data = np.array(X)
        target = np.array(y)
        model.fit(data, target)

        # 自动创建模型保存文件夹（使用脚本所在目录的绝对路径）
        _current_dir = os.path.dirname(os.path.abspath(__file__))
        save_dir = os.path.join(_current_dir, "model_for_NB")
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)
        save_path = os.path.join(save_dir, "model.pickle")
        joblib.dump(model, save_path)
        self.model = model
        return model

    def compute_accuracy(self):
        all_cnt = 0
        correct_cnt = 0
        for file in os.listdir(detailed_questions_dir_path):
            file_path = os.path.join(detailed_questions_dir_path, file)
            if os.path.isdir(file_path):
                continue
            filename = os.path.basename(file_path)
            if '【' not in filename or '】' not in filename:
                continue
            split_right = filename.split('】')[0]
            num_part = split_right.split('【')[-1].strip()
            if not num_part.isdigit():
                continue
            true_label = int(num_part)
            for line in helper.read_file(file_path):
                vec = self.sentence_to_array(line.strip())
                pred = self.model.predict([vec])[0]
                if pred == true_label:
                    correct_cnt += 1
                all_cnt += 1
        if all_cnt == 0:
            return 0.0
        return round(correct_cnt / all_cnt, 4)

if __name__ == '__main__':
   query_process = NBmodel() # 实例化ModelProcess()类
   query_process.load_classifier_model() # 训练朴素贝叶斯模型
   print("准确率为：" + str(query_process.compute_accuracy())) # 评估模型



