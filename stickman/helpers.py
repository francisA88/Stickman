class List(list):
	def forEach(self, function):
		for i in range(len(self)):
			function(self[i])
	
	def __call__(self):
		...
	
if __name__ == '__main__':
	li = List([6,7,8,9])
	li.forEach(lambda x: print(x*x))